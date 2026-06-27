from typing import List, Dict, Optional
from pydantic import BaseModel, Field

class CandidateProfile(BaseModel):
    """
    Represents a dynamic profile of the candidate, updated throughout the interview.
    """
    strengths: List[str] = Field(default_factory=list)
    weaknesses: List[str] = Field(default_factory=list)
    topics_covered: Dict[str, int] = Field(default_factory=dict) # e.g., {"Java": 5, "Spring Boot": 3} - count of questions asked
    topics_mastered: Dict[str, float] = Field(default_factory=dict) # e.g., {"Java.Concurrency": 4.5} - average score
    overall_score_estimate: Optional[float] = Field(None, ge=0.0, le=5.0)
    communication_score_estimate: Optional[float] = Field(None, ge=0.0, le=5.0)
    confidence_score_estimate: Optional[float] = Field(None, ge=0.0, le=5.0)
    technical_depth_estimate: Optional[float] = Field(None, ge=0.0, le=5.0)
