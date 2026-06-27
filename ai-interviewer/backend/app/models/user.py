from sqlalchemy import Column, String, Boolean
from sqlalchemy.orm import relationship
from app.db.base import Base, BaseMixin
import enum

class UserRole(str, enum.Enum):
    ADMIN = "admin"
    RECRUITER = "recruiter"
    CANDIDATE = "candidate" # This might be used for candidates logging in directly, or a separate Candidate entity for interviewees

class User(Base, BaseMixin):
    __tablename__ = "users"

    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    is_active = Column(Boolean, default=True)
    is_superuser = Column(Boolean, default=False)
    role = Column(String, default=UserRole.CANDIDATE.value, nullable=False) # For Role Based Access Control

    # Relationships
    interviews_created = relationship("Interview", back_populates="creator", foreign_keys="[Interview.creator_id]")
    interviews_assigned = relationship("Interview", back_populates="interviewer", foreign_keys="[Interview.interviewer_id]")
    candidates = relationship("Candidate", back_populates="created_by")
    interview_reports = relationship("InterviewReport", back_populates="generated_by")

    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"
