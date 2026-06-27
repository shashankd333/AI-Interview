import logging
import json
from typing import Dict, Any, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.interview_agent.interview_context import InterviewContext
from app.schemas.interview_agent.interview_recommendation import InterviewRecommendation
from app.schemas.interview_report import InterviewReportCreate
from app.services.interview_agent.llm_service import llm_service
from app.services.report_service import report_service as crud_report_service # Use the existing report service

logger = logging.getLogger(__name__)

class ReportGeneratorService:
    def __init__(self):
        self.llm_service = llm_service
        self.crud_report_service = crud_report_service

    async def generate_final_report(self, db: AsyncSession, context: InterviewContext) -> InterviewRecommendation:
        """
        Generates a comprehensive final interview report and recommendation using an LLM.
        """
        system_message = (
            f"{context.llm_system_prompt} Your task is to generate a comprehensive final interview report and hiring recommendation "
            f"for a candidate who was interviewed for a {context.interview_topic} {context.interview_type} role. "
            f"Summarize the interview, highlight strengths and weaknesses, provide an overall score (0.0-5.0), "
            f"and give a clear hiring recommendation (e.g., 'Strong Hire', 'Hire', 'No Hire')."
        )

        interview_summary_text = self._summarize_interview_for_llm(context)

        user_message = (
            f"Here is the summary of the interview session:\n\n{interview_summary_text}\n\n"
            f"Candidate's current profile: {context.candidate_profile.model_dump_json()}\n\n"
            f"Generate the final report in JSON format with keys: 'overall_score', 'summary', 'strengths' (list), "
            f"'weaknesses' (list), 'areas_for_improvement' (list), 'hiring_recommendation', 'detailed_feedback' (dict)."
        )

        prompt = Prompt(
            system_message=system_message,
            user_message=user_message,
            history=context.conversation_history, # Provide full conversation history
            model_params={"temperature": 0.4, "max_tokens": 800}
        )

        try:
            llm_response = await self.llm_service.get_chat_completion(prompt)
            report_data = self._parse_llm_report_response(llm_response)

            recommendation = InterviewRecommendation(
                interview_id=context.interview_db_id,
                overall_score=report_data.get("overall_score", 0.0),
                summary=report_data.get("summary", "No summary provided."),
                strengths=report_data.get("strengths", []),
                weaknesses=report_data.get("weaknesses", []),
                areas_for_improvement=report_data.get("areas_for_improvement", []),
                hiring_recommendation=report_data.get("hiring_recommendation", "Undetermined"),
                detailed_feedback=report_data.get("detailed_feedback", {}),
                raw_ai_report=llm_response
            )

            # Persist the report to the database
            await self._persist_report_to_db(db, context, recommendation)

            logger.info(f"Final report generated for interview {context.interview_db_id}")
            return recommendation

        except Exception as e:
            logger.error(f"Error generating final report for interview {context.interview_db_id}: {e}", exc_info=True)
            # Fallback to a generic report
            return InterviewRecommendation(
                interview_id=context.interview_db_id,
                overall_score=0.0,
                summary="Report generation failed due to an internal error.",
                strengths=[],
                weaknesses=[],
                areas_for_improvement=[],
                hiring_recommendation="Error",
                detailed_feedback={"error": str(e)},
                raw_ai_report={"error": str(e)}
            )

    def _summarize_interview_for_llm(self, context: InterviewContext) -> str:
        """
        Helper to compile a summary of the interview for the LLM.
        """
        summary = f"Interview for {context.interview_topic} {context.interview_type} role.\n"
        summary += f"Candidate: {context.candidate_db_id}\n"
        summary += f"Total questions asked: {len(context.questions_asked)}\n\n"

        for i, question in enumerate(context.questions_asked):
            summary += f"Q{i+1} ({question.topic} - {question.difficulty}/5): {question.text}\n"
            if i < len(context.answers_received):
                answer = context.answers_received[i]
                summary += f"  Candidate Answer: {answer.transcript}\n"
            if i < len(context.evaluations):
                evaluation = context.evaluations[i]
                summary += f"  AI Evaluation: Score {evaluation.score}/5.0, Feedback: {evaluation.feedback}\n"
                summary += f"  Strengths: {', '.join(evaluation.strengths)}\n"
                summary += f"  Weaknesses: {', '.join(evaluation.weaknesses)}\n"
            summary += "\n"
        
        summary += f"Current Candidate Profile: {context.candidate_profile.model_dump_json()}\n"
        return summary

    def _parse_llm_report_response(self, llm_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Parses the LLM's raw response to extract report data.
        Assumes LLM returns a JSON string.
        """
        try:
            if isinstance(llm_response, str):
                parsed_response = json.loads(llm_response)
            else:
                parsed_response = llm_response
            
            overall_score = parsed_response.get("overall_score")
            if not isinstance(overall_score, (int, float)):
                raise ValueError("LLM response missing valid 'overall_score'.")
            
            summary = parsed_response.get("summary")
            if not isinstance(summary, str):
                raise ValueError("LLM response missing valid 'summary'.")

            return {
                "overall_score": float(overall_score),
                "summary": summary,
                "strengths": parsed_response.get("strengths", []),
                "weaknesses": parsed_response.get("weaknesses", []),
                "areas_for_improvement": parsed_response.get("areas_for_improvement", []),
                "hiring_recommendation": parsed_response.get("hiring_recommendation", "Undetermined"),
                "detailed_feedback": parsed_response.get("detailed_feedback", {})
            }
        except json.JSONDecodeError as e:
            logger.error(f"LLM response is not valid JSON for report: {llm_response}", exc_info=True)
            raise ValueError("LLM response is not valid JSON for report.") from e
        except Exception as e:
            logger.error(f"Failed to parse LLM report response: {llm_response}", exc_info=True)
            raise ValueError("Failed to parse LLM report response.") from e

    async def _persist_report_to_db(self, db: AsyncSession, context: InterviewContext, recommendation: InterviewRecommendation):
        """
        Persists the generated interview report to the database.
        """
        report_create = InterviewReportCreate(
            interview_id=context.interview_db_id,
            report_content=recommendation.summary, # Use summary as main content
            overall_score=recommendation.overall_score,
            summary=recommendation.summary,
            detailed_feedback={
                "strengths": recommendation.strengths,
                "weaknesses": recommendation.weaknesses,
                "areas_for_improvement": recommendation.areas_for_improvement,
                "hiring_recommendation": recommendation.hiring_recommendation,
                **recommendation.detailed_feedback # Merge with LLM's detailed feedback
            }
        )
        # The generated_by_id should be the AI system's user ID or the recruiter's ID
        # For now, we'll use the user who initiated the interview
        await self.crud_report_service.create_interview_report(db, report_create, generated_by_id=context.user_db_id)
        logger.info(f"Interview report for {context.interview_db_id} persisted to DB.")

report_generator_service = ReportGeneratorService()
