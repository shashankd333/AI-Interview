import uuid
from .transcript_service import TranscriptService
from .scoring_service import ScoringService
from .text_to_speech_service import TextToSpeechService # New import

class InterviewSession:
    def __init__(self, candidate_name: str, tts_service: TextToSpeechService): # Pass tts_service
        self.session_id = str(uuid.uuid4())
        self.candidate_name = candidate_name
        self.current_question_index = 0
        self.questions_asked = [] # Stores text of questions
        self.question_audio_paths = [] # Stores paths to audio files for questions
        self.answers_received = []
        self.evaluations = []
        self.interview_completed = False
        self.tts_service = tts_service # Store TTS service
        # Define a simple sequence of questions for now
        self.question_sequence = [
            "Explain Dependency Injection.",
            "Can you give an example of when Dependency Injection would be beneficial?",
            "What are the different types of Dependency Injection?",
            "How does Spring Boot typically handle Dependency Injection?"
        ]
        print(f"New interview session created for {candidate_name} with ID: {self.session_id}")

    def get_current_question(self):
        if self.current_question_index < len(self.question_sequence):
            question_text = self.question_sequence[self.current_question_index]
            self.questions_asked.append(question_text)

            # Generate audio for the question
            audio_path = self.tts_service.generate_speech_audio(question_text)
            self.question_audio_paths.append(audio_path) # Store the path

            return {"text": question_text, "audio_path": audio_path} # Return both text and audio path
        else:
            self.interview_completed = True
            return {"text": "Interview completed. Thank you!", "audio_path": None}

    def record_answer_and_evaluation(self, answer_transcript: str, evaluation: dict):
        self.answers_received.append(answer_transcript)
        self.evaluations.append(evaluation)
        self.current_question_index += 1


class InterviewAgent:
    def __init__(self, knowledge_base=None):
        self.knowledge_base = knowledge_base if knowledge_base else {}
        self.transcript_service = TranscriptService()
        self.scoring_service = ScoringService()
        self.text_to_speech_service = TextToSpeechService() # Initialize TTS service
        self.active_sessions = {} # To store ongoing interview sessions
        print("InterviewAgent initialized.")

    def start_interview_session(self, candidate_name: str) -> InterviewSession:
        # Pass the tts_service to the InterviewSession
        session = InterviewSession(candidate_name, self.text_to_speech_service)
        self.active_sessions[session.session_id] = session
        return session

    def get_session(self, session_id: str) -> InterviewSession:
        return self.active_sessions.get(session_id)

    async def process_candidate_audio_answer(self, session_id: str, audio_file_path: str):
        session = self.get_session(session_id)
        if not session:
            raise ValueError("Interview session not found.")
        if session.interview_completed:
            return {"message": "Interview already completed."}

        print(f"Processing audio answer for session {session_id}...")
        # 1. Transcribe the audio
        transcript = await self.transcript_service.transcribe_audio_file(audio_file_path)
        print(f"Transcript: {transcript}")

        # 2. Evaluate the answer
        evaluation = self.scoring_service.evaluate_answer(transcript)
        print(f"Evaluation: {evaluation}")

        # 3. Record answer and evaluation, and advance to next question
        session.record_answer_and_evaluation(transcript, evaluation)

        # 4. Get the next question (which now includes audio path)
        next_question_data = session.get_current_question()

        return {
            "transcript": transcript,
            "evaluation": evaluation,
            "next_question_text": next_question_data["text"], # Changed key
            "next_question_audio_url": next_question_data["audio_path"], # New key for audio URL
            "interview_completed": session.interview_completed
        }

    def review_code(self, code_snippet, question_context):
        print("Reviewing candidate's code...")
        # This will involve sending code to an LLM for review
        return {"review": "Not yet implemented", "suggestions": []}
