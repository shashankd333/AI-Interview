from typing import List, Dict, Any, Optional
from pydantic import BaseModel

class Prompt(BaseModel):
    """
    Represents a structured prompt for an LLM interaction.
    """
    system_message: str
    user_message: str
    history: Optional[List[Dict[str, str]]] = None # Previous turns for conversational context
    model_params: Dict[str, Any] = {} # e.g., temperature, max_tokens
