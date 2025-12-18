"""Prompt builder for constructing LLM prompts."""

from typing import Dict, List

from src.llm.prompts import (
    CLARIFICATION_SYSTEM_INSTRUCTION,
    CLARIFICATION_USER_TEMPLATE,
    SYSTEM_PROMPT,
    QUERY_PROMPT,
)


class PromptBuilder:
    """Builder for constructing prompts from context and query."""

    def format_context(self, results: List) -> str:
        """
        Format retrieval results into context string.

        Args:
            results: List of retrieval results from vector DB

        Returns:
            Formatted context string
        """
        context_parts = []
        for idx, result in enumerate(results, 1):
            # Extract metadata safely
            metadata = (
                result.get("metadata", {})
                if isinstance(result, dict)
                else result.metadata
            )
            content = (
                result.get("content", "")
                if isinstance(result, dict)
                else result.content
            )
            relevance_score = (
                result.get("relevance_score", 0.0)
                if isinstance(result, dict)
                else result.relevance_score
            )

            # Use actual metadata fields from our document chunks
            doc_name = metadata.get("document_name", "Unknown")
            chunk_type = metadata.get("chunk_type", "text")

            context_part = f"""
[Context {idx}]
Source: {doc_name}
Type: {chunk_type}
Content: {content}
Relevance: {relevance_score:.2f}
"""
            context_parts.append(context_part)

        return "\n".join(context_parts)

    def build_user_message(self, query: str, context: List) -> str:
        """
        Build user message from query and context.

        Args:
            query: User query
            context: Retrieved context chunks

        Returns:
            Formatted user message (context + query)
        """
        # Format context
        formatted_context = self.format_context(context)

        # Build user message using QUERY_PROMPT template
        user_message = QUERY_PROMPT.format(context=formatted_context, query=query)

        return user_message

    def build_user_message_with_history(
        self,
        query: str,
        context: List,
        conversation_history: List[Dict[str, str]] = None,
    ) -> List[Dict[str, str]]:
        """
        Build complete message array with conversation history for LLM.

        Args:
            query: Current user query
            context: Retrieved RAG context chunks
            conversation_history: Previous conversation messages

        Returns:
            List of message dicts: [
                {"role": "system", "content": "..."},
                {"role": "user", "content": "..."},
                {"role": "assistant", "content": "..."},
                ...
                {"role": "user", "content": "<context + current query>"}
            ]
        """
        messages = []

        # 1. Add system prompt
        messages.append({"role": "system", "content": SYSTEM_PROMPT})

        # 2. Add conversation history (if any)
        if conversation_history:
            messages.extend(conversation_history)

        # 3. Add current query with RAG context
        formatted_context = self.format_context(context)
        current_message = QUERY_PROMPT.format(context=formatted_context, query=query)
        messages.append({"role": "user", "content": current_message})

        return messages

    def build_clarification_messages(
        self,
        query: str,
        context: List,
        retrieval_confidence: float,
        llm_confidence: float,
        overall_confidence: float,
    ) -> list:
        """
        Build message structure for clarification question generation.

        Args:
            query: User query
            context: Retrieved context chunks
            retrieval_confidence: Retrieval confidence score
            llm_confidence: LLM confidence score
            overall_confidence: Overall confidence score

        Returns:
            List of message dictionaries with clarification-specific system and user messages
        """

        # Build user content with query, context, and confidence scores
        clarification_prompt = CLARIFICATION_USER_TEMPLATE.format(
            query=query,
            context=self.format_context(context),
            retrieval_confidence=retrieval_confidence,
            llm_confidence=llm_confidence,
            overall_confidence=overall_confidence,
        )

        return [
            {"role": "system", "content": CLARIFICATION_SYSTEM_INSTRUCTION},
            {"role": "user", "content": clarification_prompt},
        ]

    def build_user_conversation_messages(self, user_prompt: str) -> list:
        """
        Build complete message structure for LLM API.

        Args:
            user_prompt: The user message/prompt (already formatted)

        Returns:
            List of message dictionaries with system and user messages

        Examples:
            >>> builder = PromptBuilder()
            >>> messages = builder.build_messages("What is a Schengen visa?")
            >>> # Returns: [{"role": "system", "content": "..."}, {"role": "user", "content": "..."}]
        """

        return [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ]
