"""Conversation manager for handling conversation history and context."""

from typing import Dict, List

from src.chat.conversation_repository import FileConversationRepository
from src.chat.conversation_summarizer import ConversationSummarizer
from src.models import Message
from src.utils.config_loader import get_config


class ConversationManager:
    """Manages conversation history with optional summarization."""

    def __init__(self):
        self.repository = FileConversationRepository()
        self.summarizer = ConversationSummarizer()
        self.enable_summarization = get_config("conversation.enable_summarization")

    def add_message(
        self,
        message: Message,
        user_id: str,
    ) -> None:
        """
        Add a message to the conversation history.

        Args:
            user_id: User identifier
            message: Message to add
        """
        # Only save messages for logged-in users
        if not user_id:
            return

        # Save message to repository
        self.repository.save_message(user_id, message)

        # Check if storage summarization is needed
        if self.enable_summarization and self.summarizer:
            messages = self.repository.get_messages(user_id, limit=100)

            if self.summarizer.should_summarize_storage(len(messages)):
                # Summarize old messages (keep last 5)
                old_messages = messages[:-5]
                summary_message = self.summarizer.summarize_for_storage(old_messages)

                # Delete old messages and save summary
                # Note: This requires additional repository method
                # For now, we'll just save the summary
                self.repository.save_message(user_id, summary_message)

    def get_conversation_history(self, user_id: str, limit: int = 20) -> List[Message]:
        """
        Get conversation history for a user.

        Args:
            user_id: User identifier
            limit: Maximum number of messages to retrieve

        Returns:
            List of messages in chronological order
        """
        return self.repository.get_messages(user_id, limit)

    def get_messages_for_llm(
        self, user_id: str, max_messages: int = 20
    ) -> List[Dict[str, str]]:
        """
        Get conversation messages formatted for LLM chat API.

        Returns messages in OpenAI chat format with optional summarization.

        Args:
            user_id: User identifier
            max_messages: Maximum number of messages to retrieve

        Returns:
            List of message dicts: [{"role": "user", "content": "..."}, ...]
        """
        messages = self.repository.get_messages(user_id, limit=max_messages)

        if not messages:
            return []

        # Apply retrieval summarization if enabled and needed
        if self.enable_summarization and self.summarizer:
            if self.summarizer.should_summarize_retrieval(len(messages)):
                # Summarize old, keep recent 5 in full
                return self._format_with_summary(messages, recent_count=5)

        # Format all messages without summarization
        return self._format_as_chat_messages(messages)

    def get_context_for_llm(self, user_id: str, max_tokens: int = 2000) -> str:
        """
        Get conversation context formatted as string for LLM.

        DEPRECATED: Use get_messages_for_llm() for chat APIs.
        This method is kept for backward compatibility.

        Args:
            user_id: User identifier
            max_tokens: Maximum token count (approximate)

        Returns:
            Formatted conversation context string
        """
        # Fetch messages (estimate ~50 tokens per message)
        estimated_messages = max_tokens // 50
        messages = self.repository.get_messages(user_id, limit=estimated_messages)

        if not messages:
            return ""

        # Apply retrieval summarization if enabled and needed
        if self.enable_summarization and self.summarizer:
            if self.summarizer.should_summarize_retrieval(len(messages)):
                # Summarize old, keep recent 5 in full
                return self.summarizer.summarize_for_retrieval(messages, recent_count=5)

        # Format all messages without summarization
        return self._format_messages_as_string(messages)

    def clear_conversation(self, user_id: str) -> None:
        """
        Clear all conversation history for a user.

        Args:
            user_id: User identifier
        """
        self.repository.delete_conversation(user_id)

    def _format_as_chat_messages(self, messages: List[Message]) -> List[Dict[str, str]]:
        """
        Format messages as chat API format.

        Args:
            messages: List of Message objects

        Returns:
            List of message dicts for chat API
        """
        return [{"role": msg.role, "content": msg.content} for msg in messages]

    def _format_with_summary(
        self, messages: List[Message], recent_count: int = 5
    ) -> List[Dict[str, str]]:
        """
        Format messages with summarization for chat API.

        Args:
            messages: All messages
            recent_count: Number of recent messages to keep in full

        Returns:
            List of message dicts with summary + recent messages
        """
        if len(messages) <= recent_count:
            return self._format_as_chat_messages(messages)

        # Split into old and recent
        old_messages = messages[:-recent_count]
        recent_messages = messages[-recent_count:]

        # Get summary of old messages
        summary_text = self.summarizer.summarize_for_retrieval(
            old_messages, recent_count=0
        )

        # Build result: summary as system message + recent messages
        result = [
            {
                "role": "system",
                "content": f"Previous conversation summary: {summary_text}",
            }
        ]
        result.extend(self._format_as_chat_messages(recent_messages))

        return result

    def _format_messages_as_string(self, messages: List[Message]) -> str:
        """
        Format messages as conversation text string.

        Args:
            messages: List of messages to format

        Returns:
            Formatted conversation string
        """
        return "\n".join([f"{msg.role}: {msg.content}" for msg in messages])

    def cleanup_old_conversations(self, days: int = 7) -> int:
        """
        Delete old conversation files.

        Args:
            days: Delete conversations older than this many days

        Returns:
            Number of conversations deleted
        """
        if hasattr(self.repository, "cleanup_old_conversations"):
            return self.repository.cleanup_old_conversations(days)
        return 0
