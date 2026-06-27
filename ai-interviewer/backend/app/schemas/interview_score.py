from typing import Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field
from datetime import datetime
from app.models.interview_score import ScoreType # Import enum

# Shared properties
class InterviewScoreBase(BaseModel):
    score_type: Optional[ScoreType] = ScoreType.QUESTION_LEVEL
    score_value: Optional[float] = Field(None, ge=0.0, le=5.0) # e.g., 0.0 to 5.0
    feedback: Optional[str] = None
    raw_ai_response: Optional[Dict[str, Any]] = None

# Properties to receive via API on creation
class InterviewScoreCreate(InterviewScoreBase):
    interview_id: UUID
    score_type: ScoreType
    interview_question_id: Optional[UUID] = None # Required if score_type is QUESTION_LEVEL

# Properties to receive via API on update
class InterviewScoreUpdate(InterviewScoreBase):
    pass

# Properties to return via API (read model)
class InterviewScoreInDBBase(InterviewScoreBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    interview_id: UUID
    interview_question_id: Optional[UUID] = None

    class Config:
        from_attributes = True

# Additional properties to return via API
class InterviewScore(InterviewScoreInDBBase):
    pass
