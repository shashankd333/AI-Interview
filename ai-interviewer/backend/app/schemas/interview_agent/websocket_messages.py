from typing import Optional
from enum import Enum
from pydantic import BaseModel
from uuid import UUID


class WebSocketMessageType(str, Enum):
    AUDIO_CHUNK = "audio_chunk"
    START_TRANSCRIPTION = "start_transcription"
    STOP_TRANSCRIPTION = "stop_transcription"
    RESET_TRANSCRIPTION = "reset_transcription"
    START_INTERVIEW = "start_interview"
    STOP_INTERVIEW = "stop_interview"
    PING = "ping"
    TRANSCRIPT_UPDATE = "transcript_update"
    ERROR = "error"
    STATUS = "status"
    AI_QUESTION = "ai_question"
    EVALUATION = "evaluation"
    AI_AUDIO_START = "ai_audio_start"
    AI_AUDIO_CHUNK = "ai_audio_chunk"
    AI_AUDIO_END = "ai_audio_end"

class WebSocketAudioChunk(BaseModel):
    """
    Schema for incoming audio chunks from the client via WebSocket.
    The audio data itself will be raw bytes, not part of this JSON message.
    """
    type: WebSocketMessageType = WebSocketMessageType.AUDIO_CHUNK
    # No 'data' field here, as audio bytes are sent separately in binary frames
    # or as part of a multipart message if using a different protocol.
    # For simplicity, we'll assume binary frames for audio.

class WebSocketControlMessage(BaseModel):
    """
    Schema for control messages from the client via WebSocket.
    """
    type: WebSocketMessageType
    interview_id: Optional[UUID] = None
    # Additional fields can be added based on control message type
    initial_prompt: Optional[str] = None # For 'start_transcription' to prime Whisper


class WebSocketAIQuestionMessage(BaseModel):
    type: WebSocketMessageType = WebSocketMessageType.AI_QUESTION
    interview_id: UUID
    question_text: str
    question_audio_url: Optional[str] = None
    interview_completed: bool = False


class WebSocketEvaluationMessage(BaseModel):
    type: WebSocketMessageType = WebSocketMessageType.EVALUATION
    interview_id: UUID
    transcript: str
    evaluation: dict
    interview_completed: bool = False


class WebSocketAIAudioStartMessage(BaseModel):
    type: WebSocketMessageType = WebSocketMessageType.AI_AUDIO_START
    interview_id: UUID
    stream_id: str
    mime_type: str = "audio/wav"
    sample_rate: int = 16000


class WebSocketAIAudioChunkMessage(BaseModel):
    type: WebSocketMessageType = WebSocketMessageType.AI_AUDIO_CHUNK
    interview_id: UUID
    stream_id: str
    chunk_index: int
    audio_base64: str


class WebSocketAIAudioEndMessage(BaseModel):
    type: WebSocketMessageType = WebSocketMessageType.AI_AUDIO_END
    interview_id: UUID
    stream_id: str

class WebSocketTranscriptMessage(BaseModel):
    """
    Schema for outgoing transcript messages from the server via WebSocket.
    """
    type: WebSocketMessageType = WebSocketMessageType.TRANSCRIPT_UPDATE
    interview_id: UUID
    partial_transcript: Optional[str] = None
    final_transcript: Optional[str] = None
    is_final: bool
    timestamp: float # Server-side timestamp

class WebSocketErrorMessage(BaseModel):
    """
    Schema for outgoing error messages from the server via WebSocket.
    """
    type: WebSocketMessageType = WebSocketMessageType.ERROR
    interview_id: Optional[UUID] = None
    message: str
    code: int = 500

class WebSocketStatusMessage(BaseModel):
    """
    Schema for outgoing status messages from the server via WebSocket.
    """
    type: WebSocketMessageType = WebSocketMessageType.STATUS
    interview_id: UUID
    status: str # e.g., "connected", "transcribing", "stopped"
    detail: Optional[str] = None
