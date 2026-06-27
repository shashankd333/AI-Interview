from typing import List, Dict, Any
from uuid import UUID
from pydantic import BaseModel, Field

class Evaluation(BaseModel):
    """
    Represents the AI's evaluation of a candidate's answer.
    """
    id: UUID # Unique ID for this evaluation instance
    answer_id: UUID # ID of the answer being evaluated
    score: float = Field(..., ge=0.0, le=5.0) # Numerical score, e.g., 0.0 to 5.0
    feedback: str # Detailed textual feedback
    confidence: float = Field(..., ge=0.0, le=1.0) # AI's confidence in its evaluation
    raw_ai_response: Dict[str, Any] = {} # Store the raw LLM response for debugging/audit
    strengths: List[str] = [] # Identified strengths in the answer
    weaknesses: List[str] = [] # Identified weaknesses in the answer
    suggested_follow_up_topics: List[str] = [] # Topics for potential follow-up questions
