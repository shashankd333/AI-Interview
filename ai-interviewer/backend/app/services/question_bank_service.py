from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.interview_question import interview_question as crud_interview_question
from app.models.interview_question import InterviewQuestion
from app.schemas.interview_question import InterviewQuestionCreate, InterviewQuestionUpdate

class QuestionBankService:
    async def get_question(self, db: AsyncSession, question_id: UUID) -> Optional[InterviewQuestion]:
        return await crud_interview_question.get(db, id=question_id)

    async def get_questions(self, db: AsyncSession, skip: int = 0, limit: int = 100) -> List[InterviewQuestion]:
        return await crud_interview_question.get_multi(db, skip=skip, limit=limit)

    async def create_question(self, db: AsyncSession, question_in: InterviewQuestionCreate) -> InterviewQuestion:
        return await crud_interview_question.create(db, obj_in=question_in)

    async def update_question(self, db: AsyncSession, db_question: InterviewQuestion, question_in: InterviewQuestionUpdate) -> InterviewQuestion:
        return await crud_interview_question.update(db, db_obj=db_question, obj_in=question_in)

    async def delete_question(self, db: AsyncSession, question_id: UUID) -> Optional[InterviewQuestion]:
        return await crud_interview_question.remove(db, id=question_id)

    async def get_questions_for_interview(self, db: AsyncSession, interview_id: UUID) -> List[InterviewQuestion]:
        # This would be more complex in a real scenario, e.g., filtering by type, difficulty
        # For now, just return all questions associated with an interview_id
        # This requires a custom method in CRUD or a more complex query here.
        # For simplicity, let's assume crud_interview_question can filter by interview_id
        # (which it doesn't currently, so we'll add a placeholder for that)
        # For now, we'll just return all questions, this needs refinement.
        # A proper implementation would involve a custom query in crud_interview_question
        # or a more advanced filter in get_multi.
        return await crud_interview_question.get_multi(db) # Placeholder, needs actual filtering

question_bank_service = QuestionBankService()
