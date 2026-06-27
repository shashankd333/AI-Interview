import logging
from typing import Dict, Any
from uuid import UUID

from app.schemas.interview_agent.interview_context import InterviewContext, Question, Answer, Evaluation
from app.schemas.interview_score import InterviewScoreCreate, ScoreType
from app.crud.interview_score import interview_score as crud_interview_score
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

class ScoringService:
    def __init__(self):
        pass # No external dependencies for this specific service yet

    async def record_and_process_score(
        self,
        db: AsyncSession,
        interview_id: UUID,
        question_id: UUID,
        evaluation: Evaluation
    ) -> InterviewScoreCreate:
        """
        Processes the raw LLM evaluation, potentially refines the score,
        and records it in the database.
        """
        # In a more complex scenario, this service might:
        # - Apply weighting based on question difficulty
        # - Adjust score based on candidate profile
        # - Perform sentiment analysis on feedback
        
        # For now, we'll directly use the LLM's score and feedback
        score_value = evaluation.score
        feedback_text = evaluation.feedback
        raw_ai_response = evaluation.raw_ai_response

        interview_score_create = InterviewScoreCreate(
            interview_id=interview_id,
            interview_question_id=question_id,
            score_type=ScoreType.QUESTION_LEVEL,
            score_value=score_value,
            feedback=feedback_text,
            raw_ai_response=raw_ai_response
        )
        
        db_interview_score = await crud_interview_score.create(db, obj_in=interview_score_create)
        logger.info(f"Recorded score for interview {interview_id}, question {question_id}: {score_value}")
        
        # Return the Pydantic schema for consistency, or the DB model if preferred
        return interview_score_create 

    async def calculate_overall_interview_score(
        self,
        db: AsyncSession,
        interview_id: UUID,
        all_evaluations: list[Evaluation]
    ) -> InterviewScoreCreate:
        """
        Calculates an overall score for the entire interview based on all question evaluations.
        """
        if not all_evaluations:
            return InterviewScoreCreate(
                interview_id=interview_id,
                score_type=ScoreType.OVERALL_INTERVIEW,
                score_value=0.0,
                feedback="No questions answered.",
                raw_ai_response={}
            )

        total_score = sum(e.score for e in all_evaluations)
        average_score = total_score / len(all_evaluations)

        # This could be more sophisticated, e.g., using another LLM call for overall summary
        overall_feedback = f"Candidate achieved an average score of {average_score:.2f} across {len(all_evaluations)} questions."
        
        # Aggregate strengths and weaknesses
        all_strengths = [s for e in all_evaluations for s in e.strengths]
        all_weaknesses = [w for e in all_evaluations for w in e.weaknesses]

        overall_feedback += "\nStrengths: " + ", ".join(set(all_strengths)) if all_strengths else ""
        overall_feedback += "\nWeaknesses: " + ", ".join(set(all_weaknesses)) if all_weaknesses else ""

        interview_score_create = InterviewScoreCreate(
            interview_id=interview_id,
            score_type=ScoreType.OVERALL_INTERVIEW,
            score_value=average_score,
            feedback=overall_feedback,
            raw_ai_response={"aggregated_from_questions": len(all_evaluations)}
        )

        db_overall_score = await crud_interview_score.create(db, obj_in=interview_score_create)
        logger.info(f"Recorded overall score for interview {interview_id}: {average_score}")
        
        return interview_score_create

scoring_service = ScoringService()
