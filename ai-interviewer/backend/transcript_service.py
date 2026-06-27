from faster_whisper import WhisperModel
import os
import asyncio

class TranscriptService:
    def __init__(self):
        # Initialize Whisper model
        # Consider moving model loading to a more central place or using a singleton pattern
        # if multiple services need it, or if it's very memory intensive.
        self.whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
        print("Whisper model loaded in TranscriptService.")

    async def transcribe_audio_file(self, audio_file_path: str) -> str:
        """
        Transcribes an audio file using faster-whisper.
        """
        if not os.path.exists(audio_file_path):
            raise FileNotFoundError(f"Audio file not found at: {audio_file_path}")

        print(f"Transcribing audio file: {audio_file_path}")
        # faster-whisper's transcribe method is synchronous, so we can run it directly
        # or use run_in_executor if it were a long-running CPU-bound task that
        # could block the event loop. For now, we'll assume it's fast enough or
        # that the FastAPI worker handles concurrency.
        segments, info = self.whisper_model.transcribe(audio_file_path, beam_size=5)

        transcript = "".join([segment.text for segment in segments])
        print(f"Transcription complete: {transcript}")
        return transcript

    # Keeping the old method for now, but it will be removed or refactored later
    def listen_and_transcribe(self):
        print("[This method is deprecated. Use transcribe_audio_file for FastAPI integration.]")
        return "Deprecated method called."
