from sqlalchemy import Column, String, ForeignKey, Integer, Text, JSON
from sqlalchemy.orm import relationship
from app.db.base import Base, BaseMixin
from sqlalchemy.dialects.postgresql import UUID
import enum

class QuestionType(str, enum.Enum):
    TECHNICAL = "technical"
    BEHAVIORAL = "behavioral"
    CODING = "coding"
    SYSTEM_DESIGN = "system_design"
    FOLLOW_UP = "follow_up"

class InterviewQuestion(Base, BaseMixin):
    __tablename__ = "interview_questions"

    interview_id = Column(UUID(as_uuid=True), ForeignKey("interviews.id"), nullable=False)
    question_text = Column(Text, nullable=False)
    question_type = Column(String, default=QuestionType.TECHNICAL.value, nullable=False)
    expected_answer = Column(Text, nullable=True) # For AI evaluation reference
    difficulty = Column(Integer, default=3) # 1-5 scale
    order_number = Column(Integer, nullable=False) # Order in which the question is asked
    metadata_ = Column(JSON, nullable=True) # e.g., {"topic": "Java", "subtopic": "Concurrency"}

    # Relationships
    interview = relationship("Interview", back_populates="questions")
    transcripts = relationship("Transcript", back_populates="interview_question") # Link transcripts to specific questions

    def __repr__(self):
        return f"<InterviewQuestion(id={self.id}, interview_id={self.interview_id}, order={self.order_number})>"
