"""Conversation repository for storing and retrieving conversation history."""

import json
import os
import time
from abc import ABC, abstractmethod
from collections import defaultdict
from datetime import datetime
from typing import Dict, List

from sqlalchemy.orm import Session

from src.chat.schemas import ConversationORM
from src.models import Message
from src.utils.config_loader import get_config


class ConversationRepository(ABC):
    """Abstract base class for conversation storage."""

    @abstractmethod
    def save_message(self, user_id: str, message: Message) -> None:
        """Save a message to storage."""

    @abstractmethod
    def get_messages(self, user_id: str, limit: int) -> List[Message]:
        """Retrieve messages for a user."""

    @abstractmethod
    def delete_conversation(self, user_id: str) -> None:
        """Delete all messages for a user."""


# class DatabaseConversationRepository(ConversationRepository):
#     """Repository that stores conversations in PostgreSQL database using SQLAlchemy ORM."""

#     def __init__(self, session: Session = None):
#         """
#         Initialize database conversation repository.

#         Args:
#             session: SQLAlchemy session (optional, will create one if not provided)
#         """
#         self.session = session or get_session(get_config("conversation.storage_path"))
#         self._owns_session = session is None  # Track if we created the session

#     def save_message(self, user_id: str, message: Message) -> None:
#         """
#         Save a message to the database using SQLAlchemy ORM.

#         Args:
#             user_id: User identifier
#             message: Message to save
#         """
#         try:
#             # Create ORM model instance
#             conversation = ConversationModel(
#                 user_id=user_id,
#                 role=message.role,
#                 content=message.content,
#                 timestamp=message.timestamp,
#                 metadata=message.metadata,
#             )

#             # Add and commit
#             self.session.add(conversation)
#             self.session.commit()
#         except Exception as e:
#             self.session.rollback()
#             raise e

#     def get_messages(self, user_id: str, limit: int) -> List[Message]:
#         """
#         Retrieve messages for a user from the database using SQLAlchemy ORM.

#         Args:
#             user_id: User identifier
#             limit: Maximum number of messages to retrieve

#         Returns:
#             List of messages, ordered by timestamp (most recent last)
#         """
#         # Query using ORM
#         conversations = (
#             self.session.query(ConversationModel)
#             .filter(ConversationModel.user_id == user_id)
#             .order_by(ConversationModel.timestamp.desc())
#             .limit(limit)
#             .all()
#         )

#         # Convert ORM models to Message objects (reverse for chronological order)
#         messages = []
#         for conv in reversed(conversations):
#             messages.append(
#                 Message(
#                     content=conv.content,
#                     role=conv.role,
#                     timestamp=conv.timestamp,
#                     user_id=user_id,
#                     metadata=conv.metadata or {},
#                 )
#             )

#         return messages

#     def delete_conversation(self, user_id: str) -> None:
#         """
#         Delete all messages for a user from the database using SQLAlchemy ORM.

#         Args:
#             user_id: User identifier
#         """
#         try:
#             # Delete using ORM
#             self.session.query(ConversationModel).filter(
#                 ConversationModel.user_id == user_id
#             ).delete()
#             self.session.commit()
#         except Exception as e:
#             self.session.rollback()
#             raise e

#     def __del__(self):
#         """Close session if we created it."""
#         if self._owns_session and hasattr(self, "session"):
#             self.session.close()


class InMemoryConversationRepository(ConversationRepository):
    """
    Repository that stores conversations in memory.

    Persists across WebSocket reconnects for the same user_id.
    Data is lost when the application restarts.
    """

    def __init__(self, max_messages_per_user: int = 50):
        """
        Initialize in-memory conversation repository.

        Args:
            max_messages_per_user: Maximum messages to keep per user
        """
        self._storage: Dict[str, List[Message]] = defaultdict(list)
        self.max_messages_per_user = max_messages_per_user

    def save_message(self, user_id: str, message: Message) -> None:
        """
        Save a message to memory.

        Args:
            user_id: User identifier
            message: Message to save
        """
        self._storage[user_id].append(message)

        # Trim old messages if exceeding limit
        if len(self._storage[user_id]) > self.max_messages_per_user:
            self._storage[user_id] = self._storage[user_id][
                -self.max_messages_per_user :
            ]

    def get_messages(self, user_id: str, limit: int) -> List[Message]:
        """
        Retrieve messages for a user from memory.

        Args:
            user_id: User identifier
            limit: Maximum number of messages to retrieve

        Returns:
            List of messages, ordered by timestamp (most recent last)
        """
        messages = self._storage.get(user_id, [])
        return messages[-limit:] if messages else []

    def delete_conversation(self, user_id: str) -> None:
        """
        Delete all messages for a user from memory.

        Args:
            user_id: User identifier
        """
        if user_id in self._storage:
            del self._storage[user_id]


#             raise e

#     def get_messages(self, user_id: str, limit: int) -> List[Message]:
#         """
#         Retrieve messages for a user from the database using SQLAlchemy ORM.

#         Args:
#             user_id: User identifier
#             limit: Maximum number of messages to retrieve

#         Returns:
#             List of messages, ordered by timestamp (most recent last)
#         """
#         # Query using ORM
#         conversations = (
#             self.session.query(ConversationModel)
#             .filter(ConversationModel.user_id == user_id)
#             .order_by(ConversationModel.timestamp.desc())
#             .limit(limit)
#             .all()
#         )

#         # Convert ORM models to Message objects (reverse for chronological order)
#         messages = []
#         for conv in reversed(conversations):
#             messages.append(
#                 Message(
#                     content=conv.content,
#                     role=conv.role,
#                     timestamp=conv.timestamp,
#                     user_id=user_id,
#                     metadata=conv.metadata or {},
#                 )
#             )

#         return messages

#     def delete_conversation(self, user_id: str) -> None:
#         """
#         Delete all messages for a user from the database using SQLAlchemy ORM.

#         Args:
#             user_id: User identifier
#         """
#         try:
#             # Delete using ORM
#             self.session.query(ConversationModel).filter(
#                 ConversationModel.user_id == user_id
#             ).delete()
#             self.session.commit()
#         except Exception as e:
#             self.session.rollback()
#             raise e

#     def __del__(self):
#         """Close session if we created it."""
#         if self._owns_session and hasattr(self, "session"):
#             self.session.close()


class FileConversationRepository(ConversationRepository):
    """Repository that stores conversations as JSON files."""

    def __init__(self):
        """
        Initialize file conversation repository.

        Args:
            storage_path: Directory path to store conversation files
        """
        self.storage_path = get_config("conversation.storage_path")
        os.makedirs(self.storage_path, exist_ok=True)

    def _get_file_path(self, user_id: str) -> str:
        """Get the file path for a user's conversation."""
        return os.path.join(self.storage_path, f"{user_id}.json")

    def save_message(self, user_id: str, message: Message) -> None:
        """
        Save a message to a JSON file.

        Args:
            user_id: User identifier
            message: Message to save
        """
        file_path = self._get_file_path(user_id)

        # Load existing messages
        messages = []
        if os.path.exists(file_path):
            with open(file_path, "r", encoding="utf-8") as f:
                messages = json.load(f)

        # Append new message
        messages.append(
            {
                "role": message.role,
                "content": message.content,
                "timestamp": message.timestamp.isoformat(),
                "user_id": user_id,
                "metadata": message.metadata,
            }
        )

        # Save back to file
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(messages, f, indent=2, ensure_ascii=False)

    def get_messages(self, user_id: str, limit: int) -> List[Message]:
        """
        Retrieve messages for a user from JSON file.

        Args:
            user_id: User identifier
            limit: Maximum number of messages to retrieve

        Returns:
            List of messages, ordered by timestamp (most recent last)
        """
        file_path = self._get_file_path(user_id)

        if not os.path.exists(file_path):
            return []

        # Load messages from file
        with open(file_path, "r", encoding="utf-8") as f:
            messages_data = json.load(f)

        # Convert to Message objects (get last N messages)
        messages = []
        for msg_data in messages_data[-limit:]:
            messages.append(
                Message(
                    content=msg_data["content"],
                    role=msg_data["role"],
                    timestamp=datetime.fromisoformat(msg_data["timestamp"]),
                    user_id=user_id,
                    metadata=msg_data.get("metadata", {}),
                )
            )

        return messages

    def delete_conversation(self, user_id: str) -> None:
        """
        Delete conversation file for a user.

        Args:
            user_id: User identifier
        """
        file_path = self._get_file_path(user_id)
        if os.path.exists(file_path):
            os.remove(file_path)

    def cleanup_old_conversations(self, days: int = 7) -> int:
        """
        Delete conversation files older than specified days.

        Args:
            days: Delete files older than this many days

        Returns:
            Number of files deleted
        """

        if not os.path.exists(self.storage_path):
            return 0

        cutoff_time = time.time() - (days * 24 * 60 * 60)
        deleted_count = 0

        for filename in os.listdir(self.storage_path):
            if not filename.endswith(".json"):
                continue

            file_path = os.path.join(self.storage_path, filename)

            # Check file modification time
            if os.path.getmtime(file_path) < cutoff_time:
                try:
                    os.remove(file_path)
                    deleted_count += 1
                except Exception:
                    pass  # Skip files we can't delete

        return deleted_count
