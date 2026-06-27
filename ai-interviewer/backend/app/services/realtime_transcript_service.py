import asyncio
import logging
import numpy as np
import os
from typing import Dict, Any, Optional, Tuple
from uuid import UUID

from app.core.config import settings

# Make faster_whisper optional
try:
    from faster_whisper import WhisperModel
    WHISPER_AVAILABLE = True
except ImportError:
    WhisperModel = None
    WHISPER_AVAILABLE = False
    logging.warning("faster-whisper not installed. Real-time transcription will be disabled.")

logger = logging.getLogger(__name__)

class RealtimeTranscriptService:
    def __init__(self):
        self.model_size = settings.WHISPER_MODEL_SIZE
        self.device = settings.WHISPER_DEVICE
        self.compute_type = settings.WHISPER_COMPUTE_TYPE
        self.whisper_model: Optional[WhisperModel] = None
        self.load_model()

        # In-memory buffers for each active session
        self.audio_buffers: Dict[UUID, np.ndarray] = {}
        self.transcription_tasks: Dict[UUID, asyncio.Task] = {}
        self.last_partial_transcript: Dict[UUID, str] = {}
        self.last_full_transcript_time: Dict[UUID, float] = {}

        # Configuration for real-time processing
        self.buffer_duration_seconds = 3.0 # How much audio to buffer before attempting transcription
        self.sample_rate = 16000 # Whisper expects 16kHz audio
        self.bytes_per_sample = 2 # 16-bit audio (pyaudio.paInt16)

    def load_model(self):
        """Loads the Faster Whisper model."""
        if not WHISPER_AVAILABLE:
            logger.warning("faster-whisper is not installed. Transcription features will be disabled.")
            self.whisper_model = None
            return

        try:
            logger.info(f"Loading Faster Whisper model '{self.model_size}' on device '{self.device}' with compute type '{self.compute_type}'...")
            self.whisper_model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
                local_files_only=False # Allow downloading if not found locally
            )
            logger.info("Faster Whisper model loaded successfully.")
        except Exception as e:
            logger.error(f"Failed to load Faster Whisper model: {e}", exc_info=True)
            self.whisper_model = None # Ensure it's None if loading fails

    def start_session(self, session_id: UUID):
        """Initializes a new transcription session."""
        if session_id not in self.audio_buffers:
            self.audio_buffers[session_id] = np.array([], dtype=np.int16)
            self.last_partial_transcript[session_id] = ""
            self.last_full_transcript_time[session_id] = asyncio.get_event_loop().time()
            logger.info(f"Realtime transcription session started for {session_id}")

    def end_session(self, session_id: UUID):
        """Cleans up resources for an ended session."""
        if session_id in self.audio_buffers:
            del self.audio_buffers[session_id]
        if session_id in self.transcription_tasks:
            self.transcription_tasks[session_id].cancel()
            del self.transcription_tasks[session_id]
        if session_id in self.last_partial_transcript:
            del self.last_partial_transcript[session_id]
        if session_id in self.last_full_transcript_time:
            del self.last_full_transcript_time[session_id]
        logger.info(f"Realtime transcription session ended for {session_id}")

    async def process_audio_chunk(self, session_id: UUID, audio_chunk: bytes) -> Tuple[Optional[str], Optional[str]]:
        """
        Processes an incoming audio chunk for a given session.
        Returns (partial_transcript, final_transcript).
        """
        if self.whisper_model is None:
            logger.error("Whisper model not loaded. Cannot process audio.")
            return None, None

        if session_id not in self.audio_buffers:
            self.start_session(session_id)

        # Convert bytes to numpy array (assuming 16-bit PCM, mono, 16kHz)
        # Ensure audio_chunk is not empty
        if not audio_chunk:
            return None, None

        try:
            np_chunk = np.frombuffer(audio_chunk, dtype=np.int16)
            self.audio_buffers[session_id] = np.concatenate((self.audio_buffers[session_id], np_chunk))
        except Exception as e:
            logger.error(f"Error processing audio chunk for session {session_id}: {e}", exc_info=True)
            return None, None

        # Calculate current buffer duration
        current_buffer_samples = len(self.audio_buffers[session_id])
        current_buffer_duration = current_buffer_samples / self.sample_rate

        partial_transcript = None
        final_transcript = None

        # Trigger transcription if enough audio is buffered or if a task is not already running
        if current_buffer_duration >= self.buffer_duration_seconds and session_id not in self.transcription_tasks:
            # Create a copy of the buffer for transcription
            audio_to_transcribe = self.audio_buffers[session_id].copy()
            
            # Reset buffer for next chunks
            self.audio_buffers[session_id] = np.array([], dtype=np.int16)

            # Schedule transcription as a background task
            self.transcription_tasks[session_id] = asyncio.create_task(
                self._transcribe_buffer(session_id, audio_to_transcribe)
            )
            logger.debug(f"Transcription task started for session {session_id}")

        # Check if a transcription task has completed
        if session_id in self.transcription_tasks and self.transcription_tasks[session_id].done():
            try:
                result = await self.transcription_tasks[session_id]
                del self.transcription_tasks[session_id]
                
                if result:
                    # Simple logic to determine if it's a partial or final segment
                    # This needs more sophisticated VAD/silence detection in a real system
                    if result.strip() and (asyncio.get_event_loop().time() - self.last_full_transcript_time[session_id] > self.buffer_duration_seconds * 2):
                        final_transcript = self.last_partial_transcript[session_id] + " " + result
                        self.last_partial_transcript[session_id] = ""
                        self.last_full_transcript_time[session_id] = asyncio.get_event_loop().time()
                    else:
                        partial_transcript = self.last_partial_transcript[session_id] + " " + result
                        self.last_partial_transcript[session_id] = partial_transcript
            except asyncio.CancelledError:
                logger.info(f"Transcription task for {session_id} was cancelled.")
            except Exception as e:
                logger.error(f"Error in transcription task for session {session_id}: {e}", exc_info=True)
        
        return partial_transcript.strip() if partial_transcript else None, final_transcript.strip() if final_transcript else None

    async def _transcribe_buffer(self, session_id: UUID, audio_buffer: np.ndarray) -> Optional[str]:
        """
        Internal method to perform transcription on a given audio buffer.
        """
        if self.whisper_model is None:
            return None
        
        # Convert numpy array to float32 as expected by Faster Whisper
        audio_float32 = audio_buffer.astype(np.float32) / 32768.0 # Normalize to [-1, 1]

        try:
            # The transcribe method is synchronous, so it will block the event loop.
            # For production, consider running this in a thread pool executor if it's a bottleneck.
            # `segments` is an iterator, so we need to consume it.
            segments, info = self.whisper_model.transcribe(
                audio_float32,
                beam_size=5,
                vad_filter=True, # Use VAD to filter out silence
                vad_parameters=dict(min_silence_duration_ms=500) # Adjust VAD sensitivity
            )
            
            full_text = "".join([segment.text for segment in segments])
            logger.debug(f"Transcribed segment for {session_id}: {full_text}")
            return full_text
        except Exception as e:
            logger.error(f"Error during Faster Whisper transcription for session {session_id}: {e}", exc_info=True)
            return None

    async def transcribe_audio_file(self, audio_file_path: str) -> str:
        """
        Transcribes an audio file using faster-whisper (for non-realtime use, e.g., REST API).
        """
        if self.whisper_model is None:
            raise RuntimeError("Whisper model not loaded.")
        
        if not os.path.exists(audio_file_path):
            raise FileNotFoundError(f"Audio file not found at: {audio_file_path}")

        logger.info(f"Transcribing audio file: {audio_file_path}")
        segments, info = self.whisper_model.transcribe(audio_file_path, beam_size=5)
        transcript = "".join([segment.text for segment in segments])
        logger.info(f"Transcription complete: {transcript}")
        return transcript

realtime_transcript_service = RealtimeTranscriptService()
