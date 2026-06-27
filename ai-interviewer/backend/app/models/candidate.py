from sqlalchemy import Column, String, ForeignKey
from sqlalchemy.orm import relationship
from app.db.base import Base, BaseMixin
from sqlalchemy.dialects.postgresql import UUID

class Candidate(Base, BaseMixin):
    __tablename__ = "candidates"

    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    phone_number = Column(String, nullable=True)
    resume_url = Column(String, nullable=True) # Link to candidate's resume
    status = Column(String, default="new") # e.g., "new", "interviewing", "offered", "rejected"

    # Foreign key to the User who created this candidate entry
    created_by_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)

    # Relationships
    created_by = relationship("User", back_populates="candidates")
    interviews = relationship("Interview", back_populates="candidate")

    def __repr__(self):
        return f"<Candidate(id={self.id}, email='{self.email}', status='{self.status}')>"
