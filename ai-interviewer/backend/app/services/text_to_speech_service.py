import os
import uuid
import logging
import math
import wave
import struct
from typing import Optional

from app.core.config import settings

logger = logging.getLogger(__name__)

# Try to import piper, but make it optional
try:
    from piper import PiperVoice
    PIPER_AVAILABLE = True
except ImportError:
    PiperVoice = None
    PIPER_AVAILABLE = False
    logger.warning("piper-tts not installed. Text-to-speech will be disabled.")

class TextToSpeechService:
    def __init__(self, model_path: str = None, config_path: str = None, output_dir: str = "static/audio"):
        """
        Initialize the Text-to-Speech service.
        TTS is optional - the service will work without it.
        """
        self.model_path = model_path or settings.PIPER_MODEL_PATH
        self.config_path = config_path or settings.PIPER_CONFIG_PATH
        self.output_dir = output_dir

        if not os.path.exists(self.output_dir):
            try:
                os.makedirs(self.output_dir, exist_ok=True)
            except Exception as e:
                logger.error(f"Failed to create output directory {self.output_dir}: {e}")

        self.voice = None
        self.fallback_audio_filename = "error_fallback.wav"

        if not PIPER_AVAILABLE:
            logger.warning("Piper TTS not available. Speech generation will be disabled.")
            return

        try:
            if self.model_path and self.config_path and \
               os.path.exists(self.model_path) and os.path.exists(self.config_path):
                self.voice = PiperVoice.load_from_file(self.model_path, self.config_path)
                logger.info("Piper TTS model loaded successfully.")
            else:
                logger.warning(
                    f"Piper model files not found. "
                    f"Model: {self.model_path}, Config: {self.config_path}. "
                    f"TTS will be disabled."
                )
        except Exception as e:
            logger.error(f"Error loading Piper TTS model: {e}. TTS will be disabled.", exc_info=True)
            self.voice = None

    def generate_speech_audio(self, text: str) -> Optional[str]:
        """
        Generates speech audio from text and saves it to a file.
        Returns the relative path to the audio file if successful, None otherwise.
        """
        if not self.voice:
            logger.debug("TTS service not initialized. Using fallback sample audio.")
            return self._get_or_create_fallback_audio()

        audio_filename = f"question_{uuid.uuid4()}.wav"
        audio_filepath = os.path.join(self.output_dir, audio_filename)

        try:
            # PiperVoice.synthesize takes text and a file path
            self.voice.synthesize(text, audio_filepath)
            logger.info(f"Generated speech for: '{text[:50]}...' at {audio_filepath}")
            return os.path.join(self.output_dir, audio_filename)  # Return relative path for serving
        except Exception as e:
            logger.error(f"Error generating speech with Piper: {e}", exc_info=True)
            return self._get_or_create_fallback_audio()

    def is_available(self) -> bool:
        """Check if TTS is available."""
        return self.voice is not None

    def _get_or_create_fallback_audio(self) -> Optional[str]:
        """Return spoken error fallback audio if present; otherwise generate a short tone fallback."""
        fallback_path = os.path.join(self.output_dir, self.fallback_audio_filename)
        try:
            if os.path.exists(fallback_path):
                return os.path.join(self.output_dir, self.fallback_audio_filename)

            # Secondary backup if spoken file is unavailable.
            tone_fallback_filename = "sample_question.wav"
            tone_fallback_path = os.path.join(self.output_dir, tone_fallback_filename)
            if not os.path.exists(tone_fallback_path):
                sample_rate = 16000
                duration_seconds = 0.8
                frequency_hz = 440.0
                amplitude = 12000

                with wave.open(tone_fallback_path, "w") as wav_file:
                    wav_file.setnchannels(1)
                    wav_file.setsampwidth(2)  # 16-bit PCM
                    wav_file.setframerate(sample_rate)

                    total_samples = int(sample_rate * duration_seconds)
                    for i in range(total_samples):
                        sample = int(amplitude * math.sin(2.0 * math.pi * frequency_hz * (i / sample_rate)))
                        wav_file.writeframes(struct.pack("<h", sample))

                logger.info(f"Created secondary tone fallback audio at {tone_fallback_path}")

            return os.path.join(self.output_dir, tone_fallback_filename)
        except Exception as exc:
            logger.error(f"Failed to create fallback sample audio: {exc}", exc_info=True)
            return None

