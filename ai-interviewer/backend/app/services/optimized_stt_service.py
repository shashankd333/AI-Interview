"""
Optimized Speech-to-Text Service for Real-time Interview Processing
Uses fast-whisper with Silero VAD for ultra-low latency and accuracy
"""
import asyncio
import logging
import numpy as np
import os
from typing import Dict, Optional, Tuple, AsyncGenerator
from uuid import UUID
from collections import deque
import io

from app.core.config import settings

logger = logging.getLogger(__name__)

# Import fast-whisper
try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WhisperModel = None
    WHISPER_AVAILABLE = False
    logger.warning("faster-whisper not installed. Transcription will be disabled.")

# Import Silero VAD for better voice detection
try:
    import silero_vad
    from silero_vad import load_silero_vad
    SILERO_VAD_AVAILABLE = True
except ImportError:
    silero_vad = None
    SILERO_VAD_AVAILABLE = False
    logger.warning("silero-vad not installed. Voice detection will be basic.")


class OptimizedSTTService:
    """
    Real-time Speech-to-Text service optimized for low-latency processing.
    Features:
    - Fast-whisper for efficient transcription
    - Silero VAD for accurate voice activity detection
    - Streaming audio processing with minimal buffering
    - Session-based context management
    """

    def __init__(self):
        self.model_size = settings.WHISPER_MODEL_SIZE or "tiny"  # Use tiny for speed
        self.device = settings.WHISPER_DEVICE or "cpu"
        self.compute_type = settings.WHISPER_COMPUTE_TYPE or "int8"
        self.beam_size = settings.TRANSCRIPTION_BEAM_SIZE or 5

        self.whisper_model: Optional[WhisperModel] = None
        self.vad_model = None

        self.sample_rate = settings.SAMPLE_RATE  # 16kHz
        self.chunk_size = settings.AUDIO_CHUNK_SIZE  # ~32ms chunks for low latency
        self.enable_vad = settings.ENABLE_VAD
        self.vad_threshold = settings.VAD_THRESHOLD

        # Session-specific buffers for real-time processing
        self.audio_buffers: Dict[UUID, deque] = {}
        self.transcription_cache: Dict[UUID, str] = {}
        self.vad_history: Dict[UUID, deque] = {}  # Track VAD state for context

        self.load_models()

    def load_models(self):
        """Load Whisper and VAD models."""
        if not WHISPER_AVAILABLE:
            logger.error("faster-whisper is not installed. Install it with: pip install faster-whisper")
            return

        try:
            logger.info(f"Loading Whisper model '{self.model_size}' on device '{self.device}'...")
            self.whisper_model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                local_files_only=False
            )
            logger.info("✓ Whisper model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load Whisper model: {e}", exc_info=True)
            self.whisper_model = None

        # Load Silero VAD for better voice detection
        if self.enable_vad and SILERO_VAD_AVAILABLE:
            try:
                logger.info("Loading Silero VAD model...")
                self.vad_model = load_silero_vad()
                logger.info("✓ Silero VAD model loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load Silero VAD: {e}", exc_info=True)
                self.vad_model = None

    def start_session(self, session_id: UUID):
        """Initialize a new transcription session."""
        if session_id not in self.audio_buffers:
            self.audio_buffers[session_id] = deque(maxlen=self.sample_rate * 30)  # 30-second max buffer
            self.transcription_cache[session_id] = ""
            self.vad_history[session_id] = deque(maxlen=10)  # Track last 10 VAD results
            logger.info(f"STT Session started for {session_id}")

    def end_session(self, session_id: UUID):
        """Clean up session resources."""
        for buffer_dict in [self.audio_buffers, self.transcription_cache, self.vad_history]:
            if session_id in buffer_dict:
                del buffer_dict[session_id]
        logger.info(f"STT Session ended for {session_id}")

    def detect_voice_activity(self, audio_chunk: np.ndarray) -> bool:
        """
        Detect voice activity using Silero VAD.
        Returns True if voice is detected, False otherwise.
        """
        if not self.enable_vad or self.vad_model is None:
            return True  # Assume voice if VAD not available

        try:
            # Silero VAD expects audio as float32 tensor [-1, 1]
            audio_float = audio_chunk.astype(np.float32) / 32768.0

            # Get VAD confidence (0-1)
            confidence = self.vad_model(audio_float, self.sample_rate)

            is_speech = confidence > self.vad_threshold
            logger.debug(f"VAD confidence: {confidence:.2f}, is_speech: {is_speech}")
            return is_speech
        except Exception as e:
            logger.error(f"Error in VAD detection: {e}")
            return True  # Default to True if error occurs

    async def process_audio_chunk(
        self,
        session_id: UUID,
        audio_chunk: bytes
    ) -> Tuple[Optional[str], bool]:
        """
        Process incoming audio chunk and return transcription if available.

        Args:
            session_id: Session UUID
            audio_chunk: Raw audio bytes (PCM 16-bit)

        Returns:
            Tuple of (transcription_text, is_final)
        """
        if self.whisper_model is None:
            logger.error("Whisper model not loaded")
            return None, False

        if session_id not in self.audio_buffers:
            self.start_session(session_id)

        try:
            # Convert bytes to numpy array
            if not audio_chunk:
                return None, False

            audio_array = np.frombuffer(audio_chunk, dtype=np.int16)

            # Check for voice activity
            has_voice = self.detect_voice_activity(audio_array)
            self.vad_history[session_id].append(has_voice)

            # Add to buffer
            self.audio_buffers[session_id].extend(audio_array)

            # Transcribe if we have enough audio (500ms) and voice was detected
            buffer_duration_ms = (len(self.audio_buffers[session_id]) / self.sample_rate) * 1000

            # Check if we should transcribe (enough audio AND recent voice activity)
            recent_voice = any(list(self.vad_history[session_id])[-3:]) if len(self.vad_history[session_id]) > 0 else True

            if buffer_duration_ms >= 500 and recent_voice:  # 500ms min for transcription
                transcription_text = await self._transcribe_buffer(session_id)

                if transcription_text:
                    self.transcription_cache[session_id] = transcription_text
                    # Clear buffer after transcription
                    self.audio_buffers[session_id].clear()
                    return transcription_text, False  # Intermediate result

            return None, False

        except Exception as e:
            logger.error(f"Error processing audio chunk: {e}", exc_info=True)
            return None, False

    async def _transcribe_buffer(self, session_id: UUID) -> Optional[str]:
        """
        Transcribe audio buffer using Whisper.
        Runs in thread pool to avoid blocking event loop.
        """
        if self.whisper_model is None:
            return None

        try:
            buffer_data = np.array(list(self.audio_buffers[session_id]), dtype=np.int16)
            if len(buffer_data) == 0:
                return None

            # Convert to float32 [-1, 1] for Whisper
            audio_float32 = buffer_data.astype(np.float32) / 32768.0

            # Run transcription in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            transcription = await loop.run_in_executor(
                None,
                self._transcribe_sync,
                audio_float32
            )
            return transcription

        except Exception as e:
            logger.error(f"Transcription error: {e}", exc_info=True)
            return None

    def _transcribe_sync(self, audio_float32: np.ndarray) -> Optional[str]:
        """Synchronous transcription (runs in thread pool)."""
        try:
            segments, info = self.whisper_model.transcribe(
                audio_float32,
                beam_size=self.beam_size,
                vad_filter=self.enable_vad,
                vad_parameters=dict(min_silence_duration_ms=300),
                language="en"
            )

            text = "".join([segment.text.strip() for segment in segments])
            logger.debug(f"Transcribed: {text}")
            return text.strip() if text else None

        except Exception as e:
            logger.error(f"Sync transcription error: {e}", exc_info=True)
            return None

    async def transcribe_audio_file(self, file_path: str) -> str:
        """Transcribe a complete audio file (for batch processing)."""
        if self.whisper_model is None:
            raise RuntimeError("Whisper model not loaded")

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Audio file not found: {file_path}")

        try:
            logger.info(f"Transcribing file: {file_path}")
            loop = asyncio.get_event_loop()
            transcription = await loop.run_in_executor(
                None,
                self._transcribe_file_sync,
                file_path
            )
            return transcription

        except Exception as e:
            logger.error(f"File transcription error: {e}", exc_info=True)
            raise

    def _transcribe_file_sync(self, file_path: str) -> str:
        """Synchronous file transcription."""
        segments, info = self.whisper_model.transcribe(
            file_path,
            beam_size=self.beam_size,
            language="en"
        )
        return "".join([segment.text.strip() for segment in segments])

    def get_session_stats(self, session_id: UUID) -> Dict:
        """Get statistics for a session (for debugging/monitoring)."""
        return {
            "session_id": str(session_id),
            "buffer_samples": len(self.audio_buffers.get(session_id, [])),
            "buffer_duration_ms": (len(self.audio_buffers.get(session_id, [])) / self.sample_rate * 1000),
            "cached_text": self.transcription_cache.get(session_id, ""),
            "vad_history": list(self.vad_history.get(session_id, []))
        }


# Global singleton instance
optimized_stt_service = OptimizedSTTService()

