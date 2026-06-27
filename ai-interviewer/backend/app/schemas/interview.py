from typing import Optional
from uuid import UUID
from pydantic import BaseModel, Field
from datetime import datetime
from app.models.interview import InterviewStatus, InterviewType # Import enums

# Shared properties
class InterviewBase(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[InterviewStatus] = InterviewStatus.SCHEDULED
    interview_type: Optional[InterviewType] = InterviewType.TECHNICAL
    scheduled_at: Optional[datetime] = None
    duration_minutes: Optional[int] = Field(None, ge=1) # Greater than or equal to 1 minute

# Properties to receive via API on creation
class InterviewCreate(InterviewBase):
    title: str
    candidate_id: UUID
    scheduled_at: datetime
    # creator_id and interviewer_id will be set by the service layer

# Properties to receive via API on update
class InterviewUpdate(InterviewBase):
    pass

# Properties to return via API (read model)
class InterviewInDBBase(InterviewBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    candidate_id: UUID
    creator_id: UUID
    interviewer_id: Optional[UUID] = None

    class Config:
        from_attributes = True

# Additional properties to return via API
class Interview(InterviewInDBBase):
    pass
