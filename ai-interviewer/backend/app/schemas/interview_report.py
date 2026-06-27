from typing import Optional, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field
from datetime import datetime

# Shared properties
class InterviewReportBase(BaseModel):
    report_content: Optional[str] = None
    overall_score: Optional[float] = Field(None, ge=0.0, le=5.0)
    summary: Optional[str] = None
    detailed_feedback: Optional[Dict[str, Any]] = None

# Properties to receive via API on creation
class InterviewReportCreate(InterviewReportBase):
    interview_id: UUID
    report_content: str
    # generated_by_id will be set by the service layer

# Properties to receive via API on update
class InterviewReportUpdate(InterviewReportBase):
    pass

# Properties to return via API (read model)
class InterviewReportInDBBase(InterviewReportBase):
    id: UUID
    created_at: datetime
    updated_at: datetime
    interview_id: UUID
    generated_by_id: UUID

    class Config:
        from_attributes = True

# Additional properties to return via API
class InterviewReport(InterviewReportInDBBase):
    pass
