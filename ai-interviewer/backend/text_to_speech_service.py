import os
import uuid
from piper import PiperVoice

class TextToSpeechService:
    def __init__(self, model_path: str = None, config_path: str = None, output_dir: str = "static/audio"):
        # Default paths for Piper model and config.
        # You MUST replace these with the actual paths to your downloaded Piper model files.
        # Example: model_path="path/to/your/downloaded/en_US-lessac-medium.onnx"
        #          config_path="path/to/your/downloaded/en_US-lessac-medium.onnx.json"
        self.model_path = model_path if model_path else os.getenv("PIPER_MODEL_PATH", "path/to/your/downloaded/en_US-lessac-medium.onnx")
        self.config_path = config_path if config_path else os.getenv("PIPER_CONFIG_PATH", "path/to/your/downloaded/en_US-lessac-medium.onnx.json")
        self.output_dir = output_dir

        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

        self.voice = None
        try:
            if os.path.exists(self.model_path) and os.path.exists(self.config_path):
                self.voice = PiperVoice.load_from_file(self.model_path, self.config_path)
                print("Piper TTS model loaded successfully.")
            else:
                print(f"WARNING: Piper model files not found at {self.model_path} or {self.config_path}. TTS will be disabled.")
                print("Please set PIPER_MODEL_PATH and PIPER_CONFIG_PATH environment variables or pass them to the constructor.")
        except Exception as e:
            print(f"ERROR loading Piper TTS model: {e}. TTS will be disabled.")
            self.voice = None

    def generate_speech_audio(self, text: str) -> Optional[str]:
        """
        Generates speech audio from text and saves it to a file.
        Returns the relative path to the audio file if successful, None otherwise.
        """
        if not self.voice:
            print("TTS service not initialized. Cannot generate speech.")
            return None

        audio_filename = f"question_{uuid.uuid4()}.wav"
        audio_filepath = os.path.join(self.output_dir, audio_filename)

        try:
            # PiperVoice.synthesize takes text and a file path
            self.voice.synthesize(text, audio_filepath)
            print(f"Generated speech for: '{text[:50]}...' at {audio_filepath}")
            return os.path.join(self.output_dir, audio_filename) # Return relative path for serving
        except Exception as e:
            print(f"Error generating speech with Piper: {e}")
            return None
