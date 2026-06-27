from typing import Optional
from uuid import UUID
from pydantic import BaseModel, EmailStr, Field
from datetime import datetime

# Shared properties
class CandidateBase(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = None
    resume_url: Optional[str] = None
    status: Optional[str] = "new"

# Properties to receive via API on creation
class CandidateCreate(CandidateBase):
    first_name: str
    last_name: str
    email: EmailStr
    # created_by_id will be set by the service layer based on the authenticated user

# Properties to receive via API on update
class CandidateUpdate(CandidateBase):
    pass

# Properties to return via API (read model)
class CandidateInDBBase(CandidateBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    created_by_id: UUID

    class Config:
        from_attributes = True

# Additional properties to return via API
class Candidate(CandidateInDBBase):
    pass
