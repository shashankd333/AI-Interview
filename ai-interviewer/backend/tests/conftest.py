"""
Pytest configuration and shared fixtures for test suite.
"""
import pytest
import base64
import io
import wave
import struct
import math


@pytest.fixture
def mock_audio_base64():
    """
    Generates a minimal valid WAV file as base64 for testing purposes.
    This creates a simple sine wave tone that can be used for mock questions.
    """
    sample_rate = 16000
    duration_seconds = 0.5  # 500ms tone
    frequency_hz = 440.0  # A4 note
    amplitude = 12000

    # Create WAV file in memory
    wav_buffer = io.BytesIO()
    with wave.open(wav_buffer, "w") as wav_file:
        wav_file.setnchannels(1)  # Mono
        wav_file.setsampwidth(2)  # 16-bit PCM
        wav_file.setframerate(sample_rate)

        total_samples = int(sample_rate * duration_seconds)
        for i in range(total_samples):
            sample = int(amplitude * math.sin(2.0 * math.pi * frequency_hz * (i / sample_rate)))
            wav_file.writeframes(struct.pack("<h", sample))

    # Get the bytes and encode as base64
    wav_buffer.seek(0)
    audio_bytes = wav_buffer.read()
    audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
    return audio_base64

