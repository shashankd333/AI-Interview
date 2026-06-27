from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.interview import interview as crud_interview
from app.models.interview import Interview
from app.schemas.interview import InterviewCreate, InterviewUpdate

class InterviewService:
    async def get_interview(self, db: AsyncSession, interview_id: UUID) -> Optional[Interview]:
        return await crud_interview.get(db, id=interview_id)

    async def get_interviews(self, db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Interview]:
        return await crud_interview.get_multi(db, skip=skip, limit=limit)

    async def create_interview(self, db: AsyncSession, interview_in: InterviewCreate, creator_id: UUID) -> Interview:
        interview_data = interview_in.model_dump()
        interview_data["creator_id"] = creator_id
        # Optionally set interviewer_id if it's passed in the schema or determined by logic
        return await crud_interview.create(db, obj_in=interview_data)

    async def update_interview(self, db: AsyncSession, db_interview: Interview, interview_in: InterviewUpdate) -> Interview:
        return await crud_interview.update(db, db_obj=db_interview, obj_in=interview_in)

    async def delete_interview(self, db: AsyncSession, interview_id: UUID) -> Optional[Interview]:
        return await crud_interview.remove(db, id=interview_id)

interview_service = InterviewService()
