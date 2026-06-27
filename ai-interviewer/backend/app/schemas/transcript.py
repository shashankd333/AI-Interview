from typing import Optional
from uuid import UUID
from pydantic import BaseModel
from datetime import datetime

# Shared properties
class TranscriptBase(BaseModel):
    speaker: Optional[str] = None
    text_content: Optional[str] = None
    audio_url: Optional[str] = None
    is_final: Optional[bool] = False

# Properties to receive via API on creation
class TranscriptCreate(TranscriptBase):
    interview_id: UUID
    speaker: str
    text_content: str
    interview_question_id: Optional[UUID] = None

# Properties to receive via API on update
class TranscriptUpdate(TranscriptBase):
    pass

# Properties to return via API (read model)
class TranscriptInDBBase(TranscriptBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    interview_id: UUID
    interview_question_id: Optional[UUID] = None

    class Config:
        from_attributes = True

# Additional properties to return via API
class Transcript(TranscriptInDBBase):
    pass
