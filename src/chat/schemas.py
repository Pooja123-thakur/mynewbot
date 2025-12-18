"""SQLAlchemy ORM models for database tables."""

from datetime import datetime

from sqlalchemy import JSON, Column, DateTime, Index, Integer, String, Text
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()


class ConversationORM(Base):
    """ORM model for conversations table."""

    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(String(255), nullable=False, index=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    timestamp = Column(DateTime, nullable=False, default=datetime.utcnow)
    meta_data = Column(JSON, nullable=True)

    # Composite index for efficient queries
    __table_args__ = (Index("idx_user_timestamp", "user_id", "timestamp"),)

    def __repr__(self):
        return f"<Conversation(user_id={self.user_id}, role={self.role}, timestamp={self.timestamp})>"
