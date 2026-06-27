from typing import Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field
from datetime import datetime
from app.models.interview_question import QuestionType # Import enum

# Shared properties
class InterviewQuestionBase(BaseModel):
    question_text: Optional[str] = None
    question_type: Optional[QuestionType] = QuestionType.TECHNICAL
    expected_answer: Optional[str] = None
    difficulty: Optional[int] = Field(None, ge=1, le=5) # 1-5 scale
    order_number: Optional[int] = Field(None, ge=0)
    metadata_: Optional[Dict[str, Any]] = Field(None, alias="metadata") # Use alias for JSON field

# Properties to receive via API on creation
class InterviewQuestionCreate(InterviewQuestionBase):
    interview_id: UUID
    question_text: str
    order_number: int

# Properties to receive via API on update
class InterviewQuestionUpdate(InterviewQuestionBase):
    pass

# Properties to return via API (read model)
class InterviewQuestionInDBBase(InterviewQuestionBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    interview_id: UUID

    class Config:
        from_attributes = True
        populate_by_name = True # Allow using alias for metadata_

# Additional properties to return via API
class InterviewQuestion(InterviewQuestionInDBBase):
    pass
