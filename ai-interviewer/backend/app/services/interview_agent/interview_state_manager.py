import logging
import base64
import io
import math
import os
import struct
import wave
from typing import Dict, Any, Optional
from uuid import UUID, uuid4
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation
from app.schemas.interview_agent.interview_recommendation import InterviewRecommendation
from app.schemas.transcript import TranscriptCreate
from app.crud.transcript import transcript as crud_transcript
from app.crud.interview_question import interview_question as crud_interview_question
from app.crud.interview import interview as crud_interview
from app.models.interview import InterviewStatus

from app.services.interview_agent.question_generator_service import question_generator_service
from app.services.interview_agent.answer_analyzer_service import answer_analyzer_service
from app.services.interview_agent.scoring_service import scoring_service
from app.services.interview_agent.follow_up_question_service import follow_up_question_service
from app.services.interview_agent.candidate_profiler_service import candidate_profiler_service
from app.services.text_to_speech_service import TextToSpeechService # For generating question audio
from app.core.config import settings

logger = logging.getLogger(__name__)

class InterviewStateManager:
    def __init__(self):
        self.active_sessions: Dict[UUID, InterviewContext] = {}
        self.tts_service = TextToSpeechService(
            model_path=settings.PIPER_MODEL_PATH,
            config_path=settings.PIPER_CONFIG_PATH
        )

    def create_interview_context(
        self,
        session_id: UUID,
        interview_db_id: UUID,
        candidate_db_id: UUID,
        user_db_id: UUID,
        interview_topic: str,
        interview_type: str,
        target_difficulty: int = 3
    ) -> InterviewContext:
        """
        Initializes and stores a new InterviewContext for a session.
        """
        context = InterviewContext(
            session_id=session_id,
            interview_db_id=interview_db_id,
            candidate_db_id=candidate_db_id,
            user_db_id=user_db_id,
            interview_topic=interview_topic,
            interview_type=interview_type,
            target_difficulty=target_difficulty
        )
        self.active_sessions[session_id] = context
        logger.info(f"Interview context created for session {session_id}")
        return context

    def get_interview_context(self, session_id: UUID) -> Optional[InterviewContext]:
        """
        Retrieves an existing InterviewContext.
        """
        return self.active_sessions.get(session_id)

    def end_interview_session(self, session_id: UUID):
        """
        Cleans up an interview session from active memory.
        """
        if session_id in self.active_sessions:
            del self.active_sessions[session_id]
            logger.info(f"Interview session {session_id} ended and removed from active memory.")

    async def get_next_question(self, db: AsyncSession, session_id: UUID) -> Dict[str, Any]:
        """
        Generates and returns the next question for the interview.
        Uses hard-coded 20+ questions for mock interviews.
        """
        context = self.get_interview_context(session_id)
        if not context:
            raise ValueError("Interview session not found.")

        if context.interview_completed:
            return {
                "question_text": "Interview completed. Thank you!",
                "question_audio_url": None,
                "interview_completed": True
            }

        question: Question

        # Try to load from hard-coded questions first (for mock interviews)
        if not hasattr(context, '_question_index'):
            context._question_index = 0
            context._all_hardcoded_questions = []

            # Load all hard-coded questions as Question objects
            from app.services.interview_agent.question_generator_service import HARDCODED_QUESTIONS

            all_questions = HARDCODED_QUESTIONS.get("behavioral", []) + HARDCODED_QUESTIONS.get("technical", [])

            for q_data in all_questions:
                context._all_hardcoded_questions.append(Question(
                    id=uuid4(),
                    text=q_data["question_text"],
                    type="behavioral" if "behavioral" in HARDCODED_QUESTIONS and q_data in HARDCODED_QUESTIONS["behavioral"] else "technical",
                    difficulty=q_data.get("difficulty", 2),
                    topic=q_data.get("topic", context.interview_topic),
                    sub_topic=q_data.get("sub_topic"),
                    expected_answer=q_data.get("expected_answer"),
                    metadata={"source": "hardcoded"}
                ))

        # Get question from hard-coded list
        if context._question_index < len(context._all_hardcoded_questions):
            question = context._all_hardcoded_questions[context._question_index]
            context._question_index += 1
        elif context.prepared_questions:
            question = context.prepared_questions.pop(0)
        else:
            # Generate follow-up or new question
            if context.questions_asked and context.answers_received:
                last_question = context.questions_asked[-1]
                last_answer = context.answers_received[-1]
                last_evaluation = context.evaluations[-1] if context.evaluations else ""
                question = await follow_up_question_service.generate_follow_up_question(
                    context, last_question, last_answer, last_evaluation
                )
            else:
                # Fallback: generate from LLM
                context.prepared_questions = await question_generator_service.generate_question_set(context, total_questions=5)
                question = context.prepared_questions.pop(0) if context.prepared_questions else None
                if not question:
                    return {
                        "question_text": "Interview completed. Thank you!",
                        "question_audio_url": None,
                        "interview_completed": True
                    }

        context.questions_asked.append(question)
        context.current_question_index += 1
        context.conversation_history.append({"role": "assistant", "content": question.text})

        # Streaming-first audio: provide speech audio payload from generated/fallback WAV when possible.
        # First check if the question already has audio (e.g., from test mocks or pre-generated)
        if question.question_audio_base64:
            question_audio_base64 = question.question_audio_base64
            question_audio_url = None
        else:
            # Generate audio from TTS
            audio_path = self.tts_service.generate_speech_audio(question.text)
            question_audio_url = self._get_static_audio_url(audio_path)
            question_audio_base64 = self._audio_file_to_base64(audio_path) if audio_path else None
            if not question_audio_base64:
                question_audio_base64 = self._build_question_audio_base64(question.text)

        question.metadata["audio_base64"] = question_audio_base64

        # Save question to DB
        db_question = await crud_interview_question.create(db, obj_in={
            "interview_id": context.interview_db_id,
            "question_text": question.text,
            "question_type": question.type,
            "expected_answer": question.expected_answer,
            "difficulty": question.difficulty,
            "order_number": context.current_question_index - 1,
            "metadata_": question.metadata
        })
        # Update the question ID in the context to match the DB ID
        context.questions_asked[-1].id = db_question.id

        # Record AI's question in transcript DB
        await crud_transcript.create(db, obj_in=TranscriptCreate(
            interview_id=context.interview_db_id,
            interview_question_id=db_question.id,
            speaker="AI",
            text_content=question.text,
            audio_url=audio_path
        ))

        # Update interview status in DB if it's the first question
        if context.current_question_index == 1:
            db_interview = await crud_interview.get(db, id=context.interview_db_id)
            if db_interview and db_interview.status == InterviewStatus.SCHEDULED:
                await crud_interview.update(db, db_obj=db_interview, obj_in={"status": InterviewStatus.IN_PROGRESS})

        return {
            "question_text": question.text,
            "question_audio_url": question_audio_url,
            "question_audio_base64": question_audio_base64,
            "question_number": context.current_question_index,
            "interview_completed": context.interview_completed
        }

    async def process_candidate_answer(self, db: AsyncSession, session_id: UUID, candidate_transcript: str) -> Dict[str, Any]:
        """
        Processes a candidate's answer, evaluates it, and determines next action (follow-up or next question).
        """
        import random

        context = self.get_interview_context(session_id)
        if not context:
            raise ValueError("Interview session not found.")
        if context.interview_completed:
            return {"message": "Interview already completed.", "interview_completed": True}

        if not context.questions_asked:
            raise ValueError("No question has been asked yet.")
        
        last_question = context.questions_asked[-1]
        
        # Create Answer object
        answer = Answer(
            id=uuid4(),
            question_id=last_question.id,
            transcript=candidate_transcript,
            received_at=datetime.utcnow()
        )
        context.answers_received.append(answer)
        context.conversation_history.append({"role": "user", "content": candidate_transcript})

        # Record candidate's answer in transcript DB
        await crud_transcript.create(db, obj_in=TranscriptCreate(
            interview_id=context.interview_db_id,
            interview_question_id=last_question.id,
            speaker="Candidate",
            text_content=candidate_transcript,
            audio_url=None
        ))

        # Analyze the answer
        evaluation = await answer_analyzer_service.analyze_answer(context, last_question, answer)
        context.evaluations.append(evaluation)
        context.conversation_history.append({"role": "assistant", "content": f"Feedback: {evaluation.feedback}"})

        # Record score in DB
        await scoring_service.record_and_process_score(
            db, context.interview_db_id, last_question.id, evaluation
        )

        # Update candidate profile
        candidate_profiler_service.update_candidate_profile(context, last_question, evaluation)

        # ============ CHECK FOR FOLLOW-UP OR NEXT QUESTION ============

        # Determine if interview should end (max 20 questions)
        if context.current_question_index >= 20:
            context.interview_completed = True
            context.end_time = datetime.utcnow()
            db_interview = await crud_interview.get(db, id=context.interview_db_id)
            if db_interview:
                await crud_interview.update(db, db_obj=db_interview, obj_in={"status": InterviewStatus.COMPLETED})
            
            await scoring_service.calculate_overall_interview_score(db, context.interview_db_id, context.evaluations)

            return {
                "answer_evaluation": evaluation.feedback,
                "score": evaluation.score,
                "interview_completed": True,
                "message": "Interview completed!"
            }

        # Check if we should ask a follow-up (50% chance for some questions)
        follow_up_question = None
        is_follow_up = False

        # Try to get follow-up from hard-coded list
        from app.services.interview_agent.question_generator_service import question_generator_service
        follow_up_text = question_generator_service.get_follow_up_for_question(last_question.text)

        if follow_up_text:
            is_follow_up = True
            follow_up_question = follow_up_text

        return {
            "answer_evaluation": evaluation.feedback,
            "score": evaluation.score,
            "question_type": "follow_up" if is_follow_up else "next",
            "next_question": follow_up_question,
            "is_follow_up": is_follow_up,
            "interview_completed": False,
            "interview_id": str(context.interview_db_id)
        }



        return {
            "transcript": candidate_transcript,
            "evaluation": evaluation.model_dump(),
            "interview_completed": context.interview_completed
        }

    def _get_static_audio_url(self, audio_path: Optional[str]) -> Optional[str]:
        if audio_path:
            # Assuming audio_path is relative to the backend directory, e.g., 'static/audio/question_uuid.wav'
            # We need to return a URL like '/static/audio/question_uuid.wav'
            # This needs to be consistent with how FastAPI serves static files.
            return f"/{audio_path}"
        return None

    def _build_question_audio_base64(self, text: str) -> str:
        """Build a lightweight WAV tone in-memory as fallback stream payload."""
        sample_rate = 16000
        duration_seconds = 0.45 + min(len(text), 180) * 0.003
        frequency_hz = 430.0
        amplitude = 9000

        with io.BytesIO() as buffer:
            with wave.open(buffer, "wb") as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)
                wav_file.setframerate(sample_rate)

                total_samples = int(sample_rate * duration_seconds)
                for i in range(total_samples):
                    sample = int(amplitude * math.sin(2.0 * math.pi * frequency_hz * (i / sample_rate)))
                    wav_file.writeframes(struct.pack("<h", sample))
            return base64.b64encode(buffer.getvalue()).decode("ascii")

    def _audio_file_to_base64(self, audio_path: Optional[str]) -> Optional[str]:
        """Load a generated WAV file and return a base64 payload for websocket streaming."""
        if not audio_path:
            return None
        try:
            if not os.path.exists(audio_path):
                return None
            with open(audio_path, "rb") as audio_file:
                return base64.b64encode(audio_file.read()).decode("ascii")
        except Exception as exc:
            logger.warning(f"Failed to read audio file for base64 streaming: {exc}")
            return None

interview_state_manager = InterviewStateManager()
