"""Conversation summarizer for compressing conversation history."""

from datetime import datetime
from typing import List

from src.utils.config_loader import get_config

from ..llm.llm_orchestrator import LLMOrchestrator
from ..llm.prompts import RETRIEVAL_SUMMARY_PROMPT, STORAGE_SUMMARY_PROMPT
from ..models import Message


class ConversationSummarizer:
    """Manages conversation summarization for storage and retrieval."""

    def __init__(self):
        """
        Initialize conversation summarizer.
        """
        self.llm_orchestrator = LLMOrchestrator()

    def summarize_for_storage(self, messages: List[Message]) -> Message:
        """
        Compress old conversations to save DB space.

        Purpose: Create a single summary message to replace old messages
        When: Triggered when message count > 50
        How: Summarize messages 1-45, keep last 5 as-is

        Args:
            messages: List of messages to summarize (typically messages[:-5])

        Returns:
            Single summary Message that replaces old messages in DB
        """
        # Build conversation text from messages
        conversation_text = "\n".join(
            [f"{msg.role}: {msg.content}" for msg in messages]
        )

        # Use prompt template from prompts.py
        summary_prompt = STORAGE_SUMMARY_PROMPT.format(
            conversation_text=conversation_text
        )

        # Generate summary using LLM
        summary_content, _ = self.llm_orchestrator.send_message(summary_prompt)

        # Create summary message
        summary_message = Message(
            content=f"[Summary of previous conversation]: {summary_content.strip()}",
            role="assistant",
            timestamp=datetime.now(),
            user_id=messages[0].user_id if messages else "system",
            metadata={"is_summary": True, "summarized_count": len(messages)},
        )

        return summary_message

    def summarize_for_retrieval(
        self, messages: List[Message], recent_count: int = 5
    ) -> str:
        """
        Reduce tokens when sending context to LLM.

        Purpose: Summarize older messages, keep recent messages in full detail
        When: Called by get_context_for_llm() when > 20 messages
        How: Summarize older messages, keep recent 5 in full

        Args:
            messages: All messages in conversation
            recent_count: Number of recent messages to keep in full (default: 5)

        Returns:
            String formatted for LLM prompt with summary + recent messages
        """
        if len(messages) <= recent_count:
            # Not enough messages to summarize, return all
            return self._format_messages(messages)

        # Split into old (to summarize) and recent (keep as-is)
        old_messages = messages[:-recent_count]
        recent_messages = messages[-recent_count:]

        # Build conversation text from old messages
        old_conversation_text = "\n".join(
            [f"{msg.role}: {msg.content}" for msg in old_messages]
        )

        # Use prompt template from prompts.py
        summary_prompt = RETRIEVAL_SUMMARY_PROMPT.format(
            conversation_text=old_conversation_text
        )

        summary, _ = self.llm_orchestrator.send_message(summary_prompt)

        # Format output: summary + recent messages
        context = f"Previous conversation summary: {summary.strip()}\n\n"
        context += "Recent conversation:\n"
        context += self._format_messages(recent_messages)

        return context

    def should_summarize_storage(self, message_count: int) -> bool:
        """
        Check if storage summarization is needed.

        Args:
            message_count: Current number of messages

        Returns:
            True if count > storage_threshold (50)
        """
        return message_count > get_config("conversation.storage_threshold")

    def should_summarize_retrieval(self, message_count: int) -> bool:
        """
        Check if retrieval summarization is needed.

        Args:
            message_count: Current number of messages

        Returns:
            True if count > retrieval_threshold (20)
        """
        return message_count > get_config("conversation.retrieval_threshold")

    def _format_messages(self, messages: List[Message]) -> str:
        """
        Format messages as conversation text.

        Args:
            messages: List of messages to format

        Returns:
            Formatted conversation string
        """
        return "\n".join([f"{msg.role}: {msg.content}" for msg in messages])
