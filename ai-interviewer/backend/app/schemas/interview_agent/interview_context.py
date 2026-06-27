from typing import List, Dict, Any, Optional
from uuid import UUID
from pydantic import BaseModel, Field
from datetime import datetime

# Forward declarations for models that will be defined later
# This helps resolve circular dependencies if models reference each other
class Question(BaseModel):
    id: UUID
    text: str
    type: str
    difficulty: int
    topic: str
    sub_topic: Optional[str] = None
    expected_answer: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)

class Answer(BaseModel):
    id: UUID
    question_id: UUID
    transcript: str
    audio_url: Optional[str] = None
    received_at: datetime

class Evaluation(BaseModel):
    id: UUID
    answer_id: UUID
    score: float
    feedback: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    raw_ai_response: Dict[str, Any] = Field(default_factory=dict)
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    suggested_follow_up_topics: List[str] = Field(default_factory=list)

class CandidateProfile(BaseModel):
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    topics_covered: Dict[str, int] = Field(default_factory=dict) # e.g., {"Java": 5, "Spring Boot": 3}
    topics_mastered: Dict[str, float] = Field(default_factory=dict)
    overall_score_estimate: Optional[float] = None
    communication_score_estimate: Optional[float] = None
    confidence_score_estimate: Optional[float] = None
    technical_depth_estimate: Optional[float] = None

class InterviewContext(BaseModel):
    """
    Represents the dynamic state of an ongoing interview session.
    This is distinct from the database Interview model, focusing on the AI agent's perspective.
    """
    session_id: UUID
    interview_db_id: UUID # Reference to the database Interview entity
    candidate_db_id: UUID # Reference to the database Candidate entity
    user_db_id: UUID # The user (recruiter) who initiated the interview

    current_question_index: int = 0
    conversation_history: List[Dict[str, str]] = Field(default_factory=list) # For LLM context (e.g., OpenAI chat format)

    questions_asked: List[Question] = Field(default_factory=list)
    prepared_questions: List[Question] = Field(default_factory=list)
    answers_received: List[Answer] = Field(default_factory=list)
    evaluations: List[Evaluation] = Field(default_factory=list)

    candidate_profile: CandidateProfile = Field(default_factory=CandidateProfile)
    
    interview_completed: bool = False
    start_time: datetime = Field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None

    # Configuration for the current interview
    interview_topic: str # e.g., "Java", "React", "Kafka"
    interview_type: str # e.g., "technical", "behavioral"
    target_difficulty: int = Field(3, ge=1, le=5) # 1-5 scale

    # Mock interview focus fields
    focus_skills: List[str] = Field(default_factory=list)
    candidate_description: str = ""
    resume_summary: Optional[str] = None

    # LLM specific context for generating questions/follow-ups
    llm_system_prompt: str = (
        "You are an AI interviewer for software developers. Ask technical questions and follow-ups. "
        "Stay strictly within the requested skill/domain and do not drift to unrelated topics. Be concise."
    )

    class Config:
        arbitrary_types_allowed = True # Allow custom types like UUID
