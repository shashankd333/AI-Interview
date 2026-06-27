from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import Column, DateTime
from sqlalchemy.sql import func
import uuid
from sqlalchemy.dialects.postgresql import UUID

Base = declarative_base()

class BaseMixin:
    """
    Mixin for common columns like id, created_at, updated_at.
    """
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4, index=True, unique=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), onupdate=func.now(), server_default=func.now(), nullable=False)

# Import all models here so that Base can discover them for Alembic
from app.models.user import User
from app.models.candidate import Candidate
from app.models.interview import Interview
from app.models.interview_question import InterviewQuestion
from app.models.transcript import Transcript
from app.models.interview_score import InterviewScore
from app.models.interview_report import InterviewReport
