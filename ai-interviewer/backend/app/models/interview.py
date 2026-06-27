from sqlalchemy import Column, String, ForeignKey, DateTime, Integer, Text
from sqlalchemy.orm import relationship
from app.db.base import Base, BaseMixin
from sqlalchemy.dialects.postgresql import UUID
import enum

class InterviewStatus(str, enum.Enum):
    SCHEDULED = "scheduled"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"

class InterviewType(str, enum.Enum):
    TECHNICAL = "technical"
    BEHAVIORAL = "behavioral"
    SYSTEM_DESIGN = "system_design"
    HR = "hr"

class Interview(Base, BaseMixin):
    __tablename__ = "interviews"

    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    status = Column(String, default=InterviewStatus.SCHEDULED.value, nullable=False)
    interview_type = Column(String, default=InterviewType.TECHNICAL.value, nullable=False)
    scheduled_at = Column(DateTime(timezone=True), nullable=False)
    duration_minutes = Column(Integer, nullable=True) # Expected duration

    # Foreign keys
    candidate_id = Column(UUID(as_uuid=True), ForeignKey("candidates.id"), nullable=False)
    creator_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False) # User who created the interview
    interviewer_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True) # User who conducts the interview (can be AI or human)

    # Relationships
    candidate = relationship("Candidate", back_populates="interviews")
    creator = relationship("User", back_populates="interviews_created", foreign_keys=[creator_id])
    interviewer = relationship("User", back_populates="interviews_assigned", foreign_keys=[interviewer_id])

    questions = relationship("InterviewQuestion", back_populates="interview", order_by="InterviewQuestion.order_number")
    transcripts = relationship("Transcript", back_populates="interview")
    scores = relationship("InterviewScore", back_populates="interview")
    report = relationship("InterviewReport", back_populates="interview", uselist=False) # One-to-one relationship

    def __repr__(self):
        return f"<Interview(id={self.id}, title='{self.title}', status='{self.status}')>"
