"""Clarification manager for handling low-confidence queries."""

from typing import List

from src.llm.llm_orchestrator import LLMOrchestrator
from src.llm.prompt_builder import PromptBuilder
from src.models import ConfidenceResult, RetrievalResult
from src.utils.config_loader import get_config


class ClarificationManager:
    """Manages clarifying questions when confidence is low."""

    def __init__(self):
        """
        Initialize clarification manager.
        """
        self.llm_orchestrator = LLMOrchestrator()
        self.confidence_threshold = get_config("confidence.threshold")
        self.max_attempts = get_config("clarification.max_attempts")
        self.__attempt_count = 0

    def should_clarify(self, confidence_result: ConfidenceResult) -> bool:
        """
        Check if clarification is needed.

        Args:
            confidence_result: Confidence result from scorer

        Returns:
            True if clarification is needed, False otherwise
        """
        # Clarify if confidence is low AND haven't exceeded max attempts
        return (
            confidence_result.overall_confidence < self.confidence_threshold
            and self.__attempt_count < self.max_attempts
        )

    def generate_clarifying_question(
        self,
        query: str,
        context: List[RetrievalResult],
        confidence_result: ConfidenceResult,
    ) -> str:
        """
        Generate a clarifying question using LLM.

        Args:
            query: Original user query
            context: Retrieved context
            confidence_result: Confidence result with breakdown

        Returns:
            Clarifying question to ask the user
        """
        # Build clarification messages with proper role separation
        messages = PromptBuilder().build_clarification_messages(
            query=query,
            context=context,
            retrieval_confidence=confidence_result.retrieval_confidence,
            llm_confidence=confidence_result.llm_confidence,
            overall_confidence=confidence_result.overall_confidence,
        )

        # Use LLM to generate clarifying question
        clarifying_question, _ = self.llm_orchestrator.send_messages(messages)
        self.__attempt_count += 1
        return clarifying_question.strip()

    def reset_attempts(self):
        """
        Reset the attempt count.
        """
        self.__attempt_count = 0
