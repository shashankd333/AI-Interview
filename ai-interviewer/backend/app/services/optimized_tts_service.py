"""
Optimized Text-to-Speech Service for Real-time Streaming
Uses Piper TTS with streaming capabilities for ultra-low latency
"""
import os
import uuid
import logging
import asyncio
import io
from typing import Optional, AsyncGenerator
import numpy as np
from pathlib import Path

from app.core.config import settings

logger = logging.getLogger(__name__)

# Import Piper TTS
try:
    from piper import PiperVoice
    PIPER_AVAILABLE = True
except ImportError:
    PiperVoice = None
    PIPER_AVAILABLE = False
    logger.warning("piper-tts not installed. Text-to-speech will be disabled.")


class OptimizedTTSService:
    """
    Real-time Text-to-Speech service optimized for low-latency streaming.
    Features:
    - Fast Piper TTS synthesis
    - Streaming audio chunks for real-time transmission
    - Caching for frequently used phrases
    - Multiple voice support
    """

    def __init__(self, model_path: Optional[str] = None, config_path: Optional[str] = None,
                 output_dir: str = "static/audio"):
        """Initialize TTS service."""
        self.model_path = model_path or settings.PIPER_MODEL_PATH
        self.config_path = config_path or settings.PIPER_CONFIG_PATH
        self.output_dir = output_dir

        # Create output directory if needed
        if not os.path.exists(self.output_dir):
            try:
                os.makedirs(self.output_dir, exist_ok=True)
            except Exception as e:
                logger.error(f"Failed to create output directory {self.output_dir}: {e}")

        self.voice = None
        self.cache: dict = {}  # Simple cache for repeated phrases
        self.stream_chunk_size = settings.TTS_STREAM_CHUNK_SIZE or 512

        self.load_model()

    def load_model(self):
        """Load Piper TTS model."""
        if not PIPER_AVAILABLE:
            logger.warning("Piper TTS not available. Install with: pip install piper-tts")
            return

        try:
            if self.model_path and self.config_path and \
               os.path.exists(self.model_path) and os.path.exists(self.config_path):
                logger.info(f"Loading Piper model from {self.model_path}...")
                self.voice = PiperVoice.load_from_file(self.model_path, self.config_path)
                logger.info("✓ Piper TTS model loaded successfully")
            else:
                logger.warning(
                    f"Piper model files not found. "
                    f"Model: {self.model_path}, Config: {self.config_path}"
                )
        except Exception as e:
            logger.error(f"Error loading Piper TTS model: {e}", exc_info=True)
            self.voice = None

    async def synthesize_to_bytes(self, text: str) -> Optional[bytes]:
        """
        Synthesize text to audio bytes synchronously.

        Args:
            text: Text to synthesize

        Returns:
            Audio bytes (WAV format) or None if failed
        """
        if not self.voice:
            logger.error("TTS service not initialized")
            return None

        try:
            # Run synthesis in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            audio_bytes = await loop.run_in_executor(
                None,
                self._synthesize_sync,
                text
            )
            return audio_bytes

        except Exception as e:
            logger.error(f"Error synthesizing text: {e}", exc_info=True)
            return None

    def _synthesize_sync(self, text: str) -> Optional[bytes]:
        """Synchronous synthesis (runs in thread pool)."""
        try:
            # Check cache first
            if text in self.cache:
                logger.debug(f"Using cached audio for: {text[:50]}...")
                return self.cache[text]

            # Synthesize to WAV in memory
            wav_file = io.BytesIO()
            self.voice.synthesize(text, wav_file)
            audio_bytes = wav_file.getvalue()

            # Cache for future use (max 50 entries to avoid memory bloat)
            if len(self.cache) < 50:
                self.cache[text] = audio_bytes

            logger.debug(f"Synthesized {len(audio_bytes)} bytes for: {text[:50]}...")
            return audio_bytes

        except Exception as e:
            logger.error(f"Sync synthesis error: {e}", exc_info=True)
            return None

    async def synthesize_streaming(self, text: str) -> AsyncGenerator[bytes, None]:
        """
        Stream synthesized audio in chunks for real-time transmission.

        Args:
            text: Text to synthesize

        Yields:
            Audio chunks (bytes)
        """
        audio_bytes = await self.synthesize_to_bytes(text)

        if not audio_bytes:
            logger.error("Failed to synthesize audio")
            return

        try:
            # Stream audio in chunks
            for i in range(0, len(audio_bytes), self.stream_chunk_size):
                chunk = audio_bytes[i:i + self.stream_chunk_size]
                yield chunk

                # Small delay between chunks for more natural streaming
                await asyncio.sleep(0.01)

        except Exception as e:
            logger.error(f"Error in streaming synthesis: {e}", exc_info=True)

    async def synthesize_to_file(self, text: str) -> Optional[str]:
        """
        Synthesize text and save to file.

        Args:
            text: Text to synthesize

        Returns:
            Path to audio file or None if failed
        """
        if not self.voice:
            logger.error("TTS service not initialized")
            return None

        audio_filename = f"question_{uuid.uuid4()}.wav"
        audio_filepath = os.path.join(self.output_dir, audio_filename)

        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                self._synthesize_to_file_sync,
                text,
                audio_filepath
            )

            logger.info(f"Generated speech for: '{text[:50]}...' at {audio_filepath}")
            return audio_filepath

        except Exception as e:
            logger.error(f"Error generating speech file: {e}", exc_info=True)
            return None

    def _synthesize_to_file_sync(self, text: str, filepath: str):
        """Synchronous file synthesis."""
        self.voice.synthesize(text, filepath)

    def is_available(self) -> bool:
        """Check if TTS service is available."""
        return self.voice is not None

    def clear_cache(self):
        """Clear the synthesis cache."""
        self.cache.clear()
        logger.info("TTS cache cleared")

    def get_stats(self) -> dict:
        """Get service statistics."""
        return {
            "available": self.is_available(),
            "model_path": self.model_path,
            "config_path": self.config_path,
            "cache_size": len(self.cache),
            "stream_chunk_size": self.stream_chunk_size,
            "output_dir": self.output_dir
        }


# Global singleton instance
optimized_tts_service = OptimizedTTSService()

