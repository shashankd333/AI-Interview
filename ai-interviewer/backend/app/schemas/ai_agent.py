from typing import Optional, Dict, Any, List
from enum import Enum
from pydantic import BaseModel, Field
from uuid import UUID


class ExperienceLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"

class AIInterviewStartResponse(BaseModel):
    interview_id: UUID
    question_text: str
    question_audio_url: Optional[str] = None
    question_audio_base64: Optional[str] = None
    interview_completed: bool
    greeting: Optional[str] = None  # Personalized greeting with candidate name
    question_number: Optional[int] = None  # Current question number
    total_questions: Optional[int] = None  # Total questions in interview
    status: Optional[str] = None  # Interview status


class MockInterviewStartRequest(BaseModel):
    skill: str = Field(..., min_length=1)
    designation: str = Field(..., min_length=1)
    experience_level: ExperienceLevel
    skills: List[str] = Field(default_factory=list)
    description: str = Field(default="")
    difficulty: Optional[int] = Field(default=None, ge=1, le=5)
    resume_text: Optional[str] = None
    resume_filename: Optional[str] = None
    # Reverted: question_audio_base64 should not be a required field in the request

class AIInterviewAnswerResponse(BaseModel):
    transcript: str
    evaluation: Dict[str, Any] # This will contain score_value, feedback, raw_ai_response
    next_question_text: Optional[str]
    next_question_audio_url: Optional[str]
    interview_completed: bool