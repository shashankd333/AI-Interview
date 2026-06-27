from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.base import CRUDBase
from app.models.candidate import Candidate
from app.schemas.candidate import CandidateCreate, CandidateUpdate # Will be defined later

class CRUDCandidate(CRUDBase[Candidate, CandidateCreate, CandidateUpdate]):
    async def get_by_email(self, db: AsyncSession, *, email: str) -> Optional[Candidate]:
        """
        Retrieve a candidate by their email address.
        """
        stmt = select(self.model).where(self.model.email == email)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

candidate = CRUDCandidate(Candidate)
