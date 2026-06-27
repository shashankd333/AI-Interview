from sqlalchemy import Column, String, ForeignKey, Text, JSON, Float # Import Float
from sqlalchemy.orm import relationship
from app.db.base import Base, BaseMixin
from sqlalchemy.dialects.postgresql import UUID

class InterviewReport(Base, BaseMixin):
    __tablename__ = "interview_reports"

    interview_id = Column(UUID(as_uuid=True), ForeignKey("interviews.id"), unique=True, nullable=False) # One-to-one with Interview
    generated_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False) # User (or AI system user) who generated the report
    report_content = Column(Text, nullable=False) # The full text content of the report
    overall_score = Column(Float, nullable=True) # Corrected from float to Float
    summary = Column(Text, nullable=True)
    detailed_feedback = Column(JSON, nullable=True) # JSON structure for detailed feedback points

    # Relationships
    interview = relationship("Interview", back_populates="report")
    generated_by = relationship("User", back_populates="interview_reports")

    def __repr__(self):
        return f"<InterviewReport(id={self.id}, interview_id={self.interview_id}, overall_score={self.overall_score})>"