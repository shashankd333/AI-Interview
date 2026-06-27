from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field
from uuid import UUID

class InterviewRecommendation(BaseModel):
    """
    Represents the final recommendation and summary generated at the end of an interview.
    """
    interview_id: UUID
    overall_score: float = Field(..., ge=0.0, le=5.0)
    summary: str
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    areas_for_improvement: List[str] = Field(default_factory=list)
    hiring_recommendation: str # e.g., "Strong Hire", "Hire", "No Hire"
    detailed_feedback: Dict[str, Any] = Field(default_factory=dict) # More structured feedback
    raw_ai_report: Dict[str, Any] = Field(default_factory=dict) # Raw LLM output for the report
