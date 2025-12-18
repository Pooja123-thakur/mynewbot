"""Response manager - RAG pipeline orchestrator."""

from datetime import datetime

from fastapi import WebSocket

from .chat.conversation_manager import ConversationManager
from .models import ConfidenceResult, Message
from .service_manager import get_service_manager
from .utils import logger


class ResponseManager:
    """
    RAG Pipeline Orchestrator using Facade Pattern.

    Simplifies complex interactions between multiple subsystems:
    - VectorRetriever: Fetch relevant chunks
    - LLMOrchestrator: Generate responses
    - ConfidenceScorer: Evaluate answer quality
    - ClarificationManager: Handle clarifying questions
    - ConversationManager: Store conversation history
    - WebSocket: Send responses to user
    """

    def __init__(self, fe_websocket: WebSocket):
        """
        Initialize response manager with shared services.

        Args:
            websocket: WebSocket connection for sending responses
        """
        self.fe_websocket = fe_websocket

        # Get shared service instances (already initialized at startup)
        service_manager = get_service_manager()
        self.vector_retriever = service_manager.get_vector_retriever()
        self.llm_orchestrator = service_manager.get_llm_orchestrator()
        self.confidence_scorer = service_manager.get_confidence_scorer()
        self.prompt_builder = service_manager.get_prompt_builder()
        self.clarification_manager = service_manager.get_clarification_manager()
        self.conversation_manager = ConversationManager()

    async def handle_query(self, query: str, user_id: str = None) -> None:
        """
        Orchestrates the entire RAG pipeline:
        1. Get conversation history for context
        2. Retrieve context from vector DB
        3. Generate response using LLM with history
        4. Evaluate confidence
        5. Decide whether to clarify or answer
        6. Save conversation

        Args:
            user_id: User identifier (required)
            query: User query
        """
        # user_id should always be provided by routes.py
        if not user_id:
            raise ValueError("user_id is required")

        # 1. Get conversation history for context
        conversation_history = self.conversation_manager.get_messages_for_llm(
            user_id, max_messages=10
        )
        logger.debug(
            "Retrieved %s messages for user %s",
            len(conversation_history),
            user_id,
        )
        if conversation_history:
            logger.debug("Last message: %s", conversation_history[-1])

        # 2. Retrieve context from vector DB
        context = self.vector_retriever.retrieve_with_reranking(query, initial_k=10)

        # 3. Generate response
        prompt = self.prompt_builder.build_user_message_with_history(
            query=query, context=context, conversation_history=conversation_history
        )
        response, logprobs = self.llm_orchestrator.send_messages(prompt)

        # 4. Evaluate confidence
        confidence_result: ConfidenceResult = self.confidence_scorer.run(
            retrieval_results=context,
            llm_logprobs=logprobs,
        )

        # 5. Decide: clarify or answer?
        # Logic: If LLM gave a definite answer (not the fallback phrase), trust it
        # regardless of retrieval confidence. This handles "chatty" queries vs RAG.

        fallback_phrase = "Sorry, I don't have proper answer."
        is_fallback = fallback_phrase in response

        if is_fallback and self.clarification_manager.should_clarify(confidence_result):
            # Generate and send clarifying question
            clarifying_question = (
                self.clarification_manager.generate_clarifying_question(
                    query, context, confidence_result
                )
            )

            await self.fe_websocket.send_json(
                {"type": "clarification", "content": clarifying_question}
            )

            # Save the clarification interaction
            # TODO: Use ConversationManager.add_message
            # self.conversation_manager.save_message(
            #     user_id, Message(role="assistant", content=clarification_question)
            # )
            clarification_msg = Message(
                content=clarifying_question,
                role="assistant",
                timestamp=datetime.now(),
                user_id=user_id,
                metadata={"type": "clarification"},
            )
            self.conversation_manager.add_message(clarification_msg, user_id)
            return

        # 6. Send Answer
        await self.fe_websocket.send_json({"type": "answer", "content": response})

        # Reset clarification attempts on successful answer
        self.clarification_manager.reset_attempts()

        # 7. Save Answer
        # Save user message
        user_msg = Message(
            content=query,
            role="user",
            timestamp=datetime.now(),
            user_id=user_id,
            metadata={},
        )
        self.conversation_manager.add_message(user_msg, user_id)

        # Save assistant message
        assistant_msg = Message(
            content=response,
            role="assistant",
            timestamp=datetime.now(),
            user_id=user_id,
            metadata={
                "confidence": confidence_result.overall_confidence,
                "retrieval_confidence": confidence_result.retrieval_confidence,
                "llm_confidence": confidence_result.llm_confidence,
            },
        )
        self.conversation_manager.add_message(assistant_msg, user_id)
