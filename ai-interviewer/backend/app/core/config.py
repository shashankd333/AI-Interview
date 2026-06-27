from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    # Database settings
    DATABASE_URL: str = "postgresql://postgres:postgres@localhost:5432/ai_interviewer_db"
    ASYNC_DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_interviewer_db" # For async SQLAlchemy

    # JWT settings
    SECRET_KEY: str = "YOUR_SUPER_SECRET_KEY" # CHANGE THIS IN PRODUCTION
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24 hours (was 30 minutes)

    # Redis settings
    REDIS_URL: str = "redis://redis:6379/0"

    # Project details
    PROJECT_NAME: str = "AI Interviewer Backend"
    API_V1_STR: str = "/api/v1"

    # CORS settings
    BACKEND_CORS_ORIGINS: list[str] = ["http://localhost", "http://localhost:3000"] # Add your frontend origins

    # AI Agent settings (placeholders for now)
    OPENAI_API_KEY: Optional[str] = None
    PIPER_MODEL_PATH: Optional[str] = None
    PIPER_CONFIG_PATH: Optional[str] = None
    WHISPER_MODEL_SIZE: str = "base" # tiny, base, small, medium, large
    WHISPER_DEVICE: str = "cpu" # cuda or cpu
    WHISPER_COMPUTE_TYPE: str = "int8" # int8, float16, etc.

    # Real-time Audio Settings (WebRTC & Low Latency)
    ENABLE_WEBRTC: bool = True
    SAMPLE_RATE: int = 16000  # 16kHz for Whisper & low latency
    AUDIO_CHUNK_SIZE: int = 512  # ~32ms at 16kHz for low latency
    ENABLE_VAD: bool = True  # Voice Activity Detection for noise reduction
    VAD_THRESHOLD: float = 0.5  # Silero VAD threshold (0-1)
    VAD_FRAME_MS: int = 96  # Frame size for VAD processing

    # TTS Streaming Settings
    TTS_STREAM_CHUNK_SIZE: int = 512  # Streaming audio chunk size
    TTS_ENABLE_REAL_TIME_SYNTHESIS: bool = True

    # Transcription Settings
    TRANSCRIPTION_BEAM_SIZE: int = 5  # Balance between speed and accuracy
    TRANSCRIPTION_USE_CACHE: bool = True  # Cache for repeated phrases

    # Logging settings
    LOG_LEVEL: str = "INFO"

    # Database DDL settings (like JPA's hibernate.ddl-auto)
    # Options: "none", "create", "create-drop", "update", "validate"
    # - none: Do nothing (use Alembic migrations only)
    # - create: Create tables on startup (doesn't drop existing)
    # - create-drop: Drop and recreate tables on startup (WARNING: data loss!)
    # - update: Update schema to match models (adds missing tables/columns)
    # - validate: Only validate schema matches models (no changes)
    DDL_AUTO: str = "update"  # Development mode - change to "none" for production

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

settings = Settings()
