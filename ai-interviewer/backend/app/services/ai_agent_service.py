import uuid
import os
import asyncio
import logging
import base64
from datetime import datetime
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)

from app.core.config import settings
from app.services.realtime_transcript_service import realtime_transcript_service
from app.services.text_to_speech_service import TextToSpeechService

# Import the new specialized services
from app.services.interview_agent.interview_state_manager import interview_state_manager
from app.services.interview_agent.question_generator_service import question_generator_service
from app.services.interview_agent.answer_analyzer_service import answer_analyzer_service
from app.services.interview_agent.scoring_service import scoring_service
from app.services.interview_agent.follow_up_question_service import follow_up_question_service
from app.services.interview_agent.candidate_profiler_service import candidate_profiler_service
from app.services.interview_agent.report_generator_service import report_generator_service

from app.models.interview import InterviewStatus, InterviewType
from app.models.interview_question import QuestionType
from app.schemas.interview import InterviewCreate
from app.schemas.interview_question import InterviewQuestionCreate
from app.schemas.transcript import TranscriptCreate
from app.schemas.interview_score import InterviewScoreCreate, ScoreType
from app.schemas.ai_agent import MockInterviewStartRequest
from app.crud.candidate import candidate as crud_candidate
from app.crud.interview import interview as crud_interview
from app.crud.interview_question import interview_question as crud_interview_question
from app.crud.transcript import transcript as crud_transcript
from app.crud.interview_score import interview_score as crud_interview_score
from sqlalchemy.ext.asyncio import AsyncSession

class AIAgentService:
    def __init__(self):
        # These services are now managed by interview_state_manager or used directly
        self.realtime_transcript_service = realtime_transcript_service
        self.text_to_speech_service = TextToSpeechService(
            model_path=settings.PIPER_MODEL_PATH,
            config_path=settings.PIPER_CONFIG_PATH
        )
        self.interview_state_manager = interview_state_manager
        self.question_generator_service = question_generator_service
        self.answer_analyzer_service = answer_analyzer_service
        self.scoring_service = scoring_service
        self.follow_up_question_service = follow_up_question_service
        self.candidate_profiler_service = candidate_profiler_service
        self.report_generator_service = report_generator_service
        
        print("AIAgentService initialized with new architecture.")

    async def start_ai_interview(
        self,
        db: AsyncSession,
        interview_id: uuid.UUID,
        candidate_id: uuid.UUID,
        creator_id: uuid.UUID,
        interview_topic: Optional[str] = None,
        interview_type: str = InterviewType.TECHNICAL.value,
        target_difficulty: int = 3,
    ) -> Dict[str, Any]:
        """
        Initializes an AI-driven interview session and gets the first question.
        """
        # Create the interview context in the state manager
        effective_topic = (interview_topic or "technical interview").strip()
        self.interview_state_manager.create_interview_context(
            session_id=interview_id, # Using interview_id as session_id
            interview_db_id=interview_id,
            candidate_db_id=candidate_id,
            user_db_id=creator_id,
            interview_topic=effective_topic,
            interview_type=interview_type,
            target_difficulty=target_difficulty
        )

        # Delegate to the state manager to get the first question
        result = await self.interview_state_manager.get_next_question(db, interview_id)
        return result

    async def process_candidate_transcript_live(
        self,
        db: AsyncSession,
        interview_id: uuid.UUID,
        candidate_transcript_text: str,
    ) -> Dict[str, Any]:
        """
        Processes final transcript text from WebSocket and returns evaluation plus next question when available.
        """
        result = await self.interview_state_manager.process_candidate_answer(
            db,
            interview_id,
            candidate_transcript_text,
        )

        if result.get("interview_completed"):
            context = self.interview_state_manager.get_interview_context(interview_id)
            if context:
                await self.report_generator_service.generate_final_report(db, context)
                self.interview_state_manager.end_interview_session(interview_id)
            return {
                **result,
                "next_question_text": None,
                "next_question_audio_url": None,
            }

        next_question = await self.interview_state_manager.get_next_question(db, interview_id)
        return {
            **result,
            "next_question_text": next_question.get("question_text"),
            "next_question_audio_url": next_question.get("question_audio_url"),
            "next_question_audio_base64": next_question.get("question_audio_base64"),
        }

    async def start_mock_interview(
        self,
        db: AsyncSession,
        creator_id: uuid.UUID,
        candidate_id: uuid.UUID,
        payload: MockInterviewStartRequest,
        resume_summary: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Creates a mock interview focused on the requested skill/designation and returns greeting + first question with audio.
        """
        from app.crud.candidate import candidate as crud_candidate

        topic_parts: List[str] = [payload.skill.strip(), payload.designation.strip()]
        if payload.skills:
            topic_parts.append(", ".join(s.strip() for s in payload.skills if s.strip()))
        if payload.description.strip():
            topic_parts.append(payload.description.strip())
        if resume_summary:
            topic_parts.append(f"Resume summary: {resume_summary.strip()}")

        interview_topic = " | ".join(part for part in topic_parts if part)
        interview_type = InterviewType.TECHNICAL.value
        target_difficulty = payload.difficulty or {
            "beginner": 1,
            "intermediate": 3,
            "advanced": 4,
            "expert": 5,
        }[payload.experience_level]

        interview = await crud_interview.create(
            db,
            obj_in={
                "title": f"Mock Interview - {payload.skill} ({payload.designation})",
                "description": payload.description or f"Mock interview for {payload.skill}.",
                "status": InterviewStatus.SCHEDULED,
                "interview_type": interview_type,
                "scheduled_at": datetime.utcnow(),
                "duration_minutes": 30,
                "candidate_id": candidate_id,
                "creator_id": creator_id,
                "interviewer_id": None,
            },
        )

        context = self.interview_state_manager.create_interview_context(
            session_id=interview.id,
            interview_db_id=interview.id,
            candidate_db_id=candidate_id,
            user_db_id=creator_id,
            interview_topic=interview_topic,
            interview_type=interview_type,
            target_difficulty=target_difficulty,
        )

        context.focus_skills = [payload.skill, payload.designation, *payload.skills]
        context.candidate_description = payload.description or ""
        context.resume_summary = resume_summary

        # Get candidate name for greeting
        candidate = await crud_candidate.get(db, candidate_id)
        candidate_name = candidate.first_name if candidate else "Candidate"

        # Generate greeting
        greeting = self.question_generator_service.get_greeting_message(candidate_name)

        # Get first question
        first_q_data = self.question_generator_service.get_first_question()
        first_question_text = first_q_data["question_text"]

        # Generate TTS audio for first question
        try:
            audio_bytes = await self.text_to_speech_service.synthesize(first_question_text)
            audio_base64 = base64.b64encode(audio_bytes).decode('utf-8')
        except Exception as e:
            logger.error(f"Error generating TTS: {e}")
            audio_base64 = ""

        return {
            "interview_id": interview.id,
            "question_text": first_question_text,
            "question_audio_url": None,  # URL for static serving
            "question_audio_base64": audio_base64,  # TTS audio in base64
            "interview_completed": False,
            "greeting": greeting,  # Personalized greeting with candidate name
            "question_number": 1,  # Current question number
            "total_questions": 20,  # Total questions in interview
            "status": "started"  # Interview status
        }


    async def process_candidate_answer(self, db: AsyncSession, interview_id: uuid.UUID, audio_file_path: str) -> Dict[str, Any]:
        """
        Processes a candidate's audio answer, transcribes it, evaluates it,
        generates a follow-up, and returns the next question.
        """
        # 1. Transcribe the audio using the realtime_transcript_service (file-based)
        candidate_transcript_text = await self.realtime_transcript_service.transcribe_audio_file(audio_file_path)

        # 2. Delegate the rest of the processing to the interview state manager
        result = await self.interview_state_manager.process_candidate_answer(db, interview_id, candidate_transcript_text)

        # If interview is completed, trigger report generation
        if result.get("interview_completed"):
            context = self.interview_state_manager.get_interview_context(interview_id)
            if context:
                await self.report_generator_service.generate_final_report(db, context)
                self.interview_state_manager.end_interview_session(interview_id) # Clean up in-memory state

        # The result already contains transcript, evaluation, next_question_text, next_question_audio_url, interview_completed
        return result

    # The _evaluate_answer_with_llm and _get_static_audio_url methods are now handled by
    # answer_analyzer_service, scoring_service, and interview_state_manager respectively.
    # The _get_static_audio_url helper is now in InterviewStateManager.
    # The direct LLM evaluation logic is in answer_analyzer_service.

ai_agent_service = AIAgentService()
