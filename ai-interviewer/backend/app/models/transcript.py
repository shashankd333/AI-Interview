from sqlalchemy import Column, String, ForeignKey, Text, Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base, BaseMixin
from sqlalchemy.dialects.postgresql import UUID

class Transcript(Base, BaseMixin):
    __tablename__ = "transcripts"

    interview_id = Column(UUID(as_uuid=True), ForeignKey("interviews.id"), nullable=False)
    interview_question_id = Column(UUID(as_uuid=True), ForeignKey("interview_questions.id"), nullable=True) # Which question this transcript is an answer to
    speaker = Column(String, nullable=False) # e.g., "AI", "Candidate"
    text_content = Column(Text, nullable=False)
    audio_url = Column(String, nullable=True) # URL to the raw audio file if stored
    is_final = Column(Boolean, default=False) # For real-time transcription, indicates if this is a final segment

    # Relationships
    interview = relationship("Interview", back_populates="transcripts")
    interview_question = relationship("InterviewQuestion", back_populates="transcripts")

    def __repr__(self):
        return f"<Transcript(id={self.id}, interview_id={self.interview_id}, speaker='{self.speaker}', is_final={self.is_final})>"
