from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.candidate import candidate as crud_candidate
from app.models.candidate import Candidate
from app.schemas.candidate import CandidateCreate, CandidateUpdate

class CandidateService:
    async def get_candidate(self, db: AsyncSession, candidate_id: UUID) -> Optional[Candidate]:
        return await crud_candidate.get(db, id=candidate_id)

    async def get_candidate_by_email(self, db: AsyncSession, email: str) -> Optional[Candidate]:
        return await crud_candidate.get_by_email(db, email=email)

    async def get_candidates(self, db: AsyncSession, skip: int = 0, limit: int = 100) -> List[Candidate]:
        return await crud_candidate.get_multi(db, skip=skip, limit=limit)

    async def create_candidate(self, db: AsyncSession, candidate_in: CandidateCreate, created_by_id: UUID) -> Candidate:
        candidate_data = candidate_in.model_dump()
        candidate_data["created_by_id"] = created_by_id
        return await crud_candidate.create(db, obj_in=candidate_data)

    async def update_candidate(self, db: AsyncSession, db_candidate: Candidate, candidate_in: CandidateUpdate) -> Candidate:
        return await crud_candidate.update(db, db_obj=db_candidate, obj_in=candidate_in)

    async def delete_candidate(self, db: AsyncSession, candidate_id: UUID) -> Optional[Candidate]:
        return await crud_candidate.remove(db, id=candidate_id)

candidate_service = CandidateService()
