from sqlalchemy import Column, String, ForeignKey, Text, Float, JSON
from sqlalchemy.orm import relationship
from app.db.base import Base, BaseMixin
from sqlalchemy.dialects.postgresql import UUID
import enum

class ScoreType(str, enum.Enum):
    QUESTION_LEVEL = "question_level"
    OVERALL_INTERVIEW = "overall_interview"
    CODE_REVIEW = "code_review"

class InterviewScore(Base, BaseMixin):
    __tablename__ = "interview_scores"

    interview_id = Column(UUID(as_uuid=True), ForeignKey("interviews.id"), nullable=False)
    interview_question_id = Column(UUID(as_uuid=True), ForeignKey("interview_questions.id"), nullable=True) # If score is for a specific question
    score_type = Column(String, default=ScoreType.QUESTION_LEVEL.value, nullable=False)
    score_value = Column(Float, nullable=True) # e.g., 0.0 to 5.0
    feedback = Column(Text, nullable=True) # Detailed AI feedback
    raw_ai_response = Column(JSON, nullable=True) # Store the raw LLM response for audit/debugging

    # Relationships
    interview = relationship("Interview", back_populates="scores")
    interview_question = relationship("InterviewQuestion") # No back_populates needed if not used from question side

    def __repr__(self):
        return f"<InterviewScore(id={self.id}, interview_id={self.interview_id}, type='{self.score_type}', value={self.score_value})>"
