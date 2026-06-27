from typing import Optional, Dict, Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload

from app.crud.interview_report import interview_report as crud_interview_report
from app.models.interview_report import InterviewReport
from app.schemas.interview_report import InterviewReportCreate, InterviewReportUpdate
from app.models.interview import Interview
from app.models.interview_question import InterviewQuestion
from app.models.transcript import Transcript
from app.models.interview_score import InterviewScore

class ReportService:
    async def get_report(self, db: AsyncSession, report_id: UUID) -> Optional[InterviewReport]:
        return await crud_interview_report.get(db, id=report_id)

    async def get_report_by_interview_id(self, db: AsyncSession, interview_id: UUID) -> Optional[InterviewReport]:
        stmt = select(InterviewReport).where(InterviewReport.interview_id == interview_id)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def generate_interview_report(self, db: AsyncSession, interview_id: UUID, generated_by_id: UUID) -> InterviewReport:
        """
        Generates a comprehensive report for a given interview.
        """
        # Fetch all relevant data for the interview
        interview_stmt = select(Interview).options(
            selectinload(Interview.candidate),
            selectinload(Interview.creator),
            selectinload(Interview.interviewer),
            selectinload(Interview.questions),
            selectinload(Interview.transcripts),
            selectinload(Interview.scores)
        ).where(Interview.id == interview_id)
        
        interview_result = await db.execute(interview_stmt)
        interview = interview_result.scalar_one_or_none()

        if not interview:
            raise ValueError(f"Interview with ID {interview_id} not found.")

        # Aggregate data and format the report content
        report_content = self._format_report_content(interview)
        overall_score, detailed_feedback = self._calculate_overall_score_and_feedback(interview)

        report_in = InterviewReportCreate(
            interview_id=interview_id,
            report_content=report_content,
            overall_score=overall_score,
            summary=f"Overall summary for interview with {interview.candidate.first_name} {interview.candidate.last_name}.",
            detailed_feedback=detailed_feedback
        )

        # Create the report in the database
        report_data = report_in.model_dump()
        report_data["generated_by_id"] = generated_by_id
        return await crud_interview_report.create(db, obj_in=report_data)

    async def update_report(self, db: AsyncSession, db_report: InterviewReport, report_in: InterviewReportUpdate) -> InterviewReport:
        return await crud_interview_report.update(db, db_obj=db_report, obj_in=report_in)

    async def delete_report(self, db: AsyncSession, report_id: UUID) -> Optional[InterviewReport]:
        return await crud_interview_report.remove(db, id=report_id)

    def _format_report_content(self, interview: Interview) -> str:
        """
        Helper to format the full text content of the report.
        This can be as simple or complex as needed, potentially using a templating engine.
        """
        content = f"--- Interview Report for {interview.candidate.first_name} {interview.candidate.last_name} ---\n\n"
        content += f"Interview Title: {interview.title}\n"
        content += f"Scheduled At: {interview.scheduled_at}\n"
        content += f"Status: {interview.status}\n"
        content += f"Type: {interview.interview_type}\n"
        content += f"Created by: {interview.creator.full_name or interview.creator.email}\n"
        if interview.interviewer:
            content += f"Conducted by: {interview.interviewer.full_name or interview.interviewer.email}\n"
        content += "\n--- Questions & Answers ---\n"

        # Sort questions by order_number
        sorted_questions = sorted(interview.questions, key=lambda q: q.order_number)

        for q in sorted_questions:
            content += f"\nQ{q.order_number + 1}: {q.question_text} (Type: {q.question_type}, Difficulty: {q.difficulty})\n"
            
            # Find transcripts and scores related to this question
            question_transcripts = [t for t in interview.transcripts if t.interview_question_id == q.id]
            question_scores = [s for s in interview.scores if s.interview_question_id == q.id]

            for t in question_transcripts:
                content += f"  [{t.speaker}]: {t.text_content}\n"
            
            for s in question_scores:
                content += f"  [AI Score]: {s.score_value}/5.0\n"
                content += f"  [AI Feedback]: {s.feedback}\n"
        
        content += "\n--- Overall Scores ---\n"
        overall_scores = [s for s in interview.scores if s.score_type == "overall_interview"]
        if overall_scores:
            for os in overall_scores:
                content += f"  Overall Score: {os.score_value}/5.0\n"
                content += f"  Overall Feedback: {os.feedback}\n"
        else:
            content += "  No overall scores available yet.\n"

        return content

    def _calculate_overall_score_and_feedback(self, interview: Interview) -> tuple[Optional[float], Dict[str, Any]]:
        """
        Helper to calculate overall score and detailed feedback structure.
        This would involve more sophisticated logic, e.g., averaging question scores,
        LLM summarization, etc.
        """
        question_scores = [s.score_value for s in interview.scores if s.score_type == "question_level" and s.score_value is not None]
        overall_score = sum(question_scores) / len(question_scores) if question_scores else None

        detailed_feedback = {
            "question_level_feedback": [
                {"question": q.question_text, "scores": [s.model_dump() for s in interview.scores if s.interview_question_id == q.id]}
                for q in interview.questions
            ],
            "summary_points": ["Candidate demonstrated good understanding of DI.", "Could improve on providing real-world examples."],
            # This would be generated by an LLM in a real scenario
        }

        return overall_score, detailed_feedback

report_service = ReportService()
