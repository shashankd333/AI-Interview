from typing import Optional
from uuid import UUID
from pydantic import BaseModel
from datetime import datetime

class Answer(BaseModel):
    """
    Represents a candidate's answer to a specific question.
    """
    id: UUID # Unique ID for this specific answer instance
    question_id: UUID # ID of the question this is an answer to
    transcript: str
    audio_url: Optional[str] = None # URL to the recorded audio of the answer
    received_at: datetime
