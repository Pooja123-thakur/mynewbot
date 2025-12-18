from pydantic import BaseModel
from typing import Literal, Optional
from datetime import datetime


class Message(BaseModel):
    """Represents a message, including content, role, timestamp, user ID, and optional metadata."""

    content: str

    role: Literal["user", "assistant"]

    timestamp: datetime
    user_id: str

    metadata: Optional[dict] = {}


class ConfidenceResult(BaseModel):
    """Represents a confidence result, including retrieval confidence, LLM confidence, overall confidence, and confidence breakdown."""

    retrieval_confidence: float
    llm_confidence: float
    overall_confidence: float
    is_confident: bool
    confidence_breakdown: dict


class ScoringWeights(BaseModel):
    """Represents the weights for scoring retrieval and LLM responses."""

    retrieval_weight: float = 0.4
    llm_weight: float = 0.6


class RetrievalResult(BaseModel):
    """Represents a retrieval result, including content, metadata, and relevance score."""

    content: str
    metadata: dict
    relevance_score: float


class ChatRequest(BaseModel):
    message: str
    user_id: str


class ChatResponse(BaseModel):
    response: str


class User(BaseModel):
    id: str
    email: Optional[str] = None
    user_type: str = "guest"
    created_at: datetime
    last_active: datetime
