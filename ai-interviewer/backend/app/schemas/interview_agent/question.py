from typing import Dict, Any, Optional
from uuid import UUID
from pydantic import BaseModel, Field

class Question(BaseModel):
    """
    Represents a single interview question generated or managed by the AI agent.
    """
    id: UUID # Unique ID for this specific question instance in the session
    text: str
    type: str # e.g., "technical", "behavioral", "coding"
    difficulty: int = Field(..., ge=1, le=5) # 1-5 scale
    topic: str # e.g., "Java", "React", "Kafka"
    sub_topic: Optional[str] = None # e.g., "Concurrency", "Hooks", "Streams"
    expected_answer: Optional[str] = None # AI's internal reference for evaluation
    question_audio_base64: Optional[str] = None # Base64 encoded audio for the question
    metadata: Dict[str, Any] = {} # Additional context, e.g., {"source": "question_bank", "version": "1.0"}
