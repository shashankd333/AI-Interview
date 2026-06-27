from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.candidate import Candidate, CandidateCreate, CandidateUpdate
from app.models.user import User
from app.services.candidate_service import candidate_service
from app.dependencies import get_current_active_recruiter, get_current_active_superuser
from app.core.exceptions import NotFoundException

router = APIRouter()

@router.get("/", response_model=List[Candidate])
async def read_candidates(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_active_recruiter), # Recruiter or Admin can view
) -> Any:
    """
    Retrieve candidates.
    """
    candidates = await candidate_service.get_candidates(db, skip=skip, limit=limit)
    return candidates

@router.post("/", response_model=Candidate, status_code=status.HTTP_201_CREATED)
async def create_candidate(
    candidate_in: CandidateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter), # Recruiter or Admin can create
) -> Any:
    """
    Create new candidate.
    """
    candidate = await candidate_service.get_candidate_by_email(db, email=candidate_in.email)
    if candidate:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A candidate with this email already exists in the system.",
        )
    new_candidate = await candidate_service.create_candidate(db, candidate_in=candidate_in, created_by_id=current_user.id)
    return new_candidate

@router.get("/{candidate_id}", response_model=Candidate)
async def read_candidate_by_id(
    candidate_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter), # Recruiter or Admin can view
) -> Any:
    """
    Get a specific candidate by ID.
    """
    candidate = await candidate_service.get_candidate(db, candidate_id=candidate_id)
    if not candidate:
        raise NotFoundException(detail="Candidate not found")
    return candidate

@router.put("/{candidate_id}", response_model=Candidate)
async def update_candidate(
    candidate_id: UUID,
    candidate_in: CandidateUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter), # Recruiter or Admin can update
) -> Any:
    """
    Update a candidate.
    """
    candidate = await candidate_service.get_candidate(db, candidate_id=candidate_id)
    if not candidate:
        raise NotFoundException(detail="Candidate not found")
    
    updated_candidate = await candidate_service.update_candidate(db, db_candidate=candidate, candidate_in=candidate_in)
    return updated_candidate

@router.delete("/{candidate_id}", response_model=Candidate)
async def delete_candidate(
    candidate_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter), # Recruiter or Admin can delete
) -> Any:
    """
    Delete a candidate.
    """
    candidate = await candidate_service.get_candidate(db, candidate_id=candidate_id)
    if not candidate:
        raise NotFoundException(detail="Candidate not found")
    
    deleted_candidate = await candidate_service.delete_candidate(db, candidate_id=candidate_id)
    return deleted_candidate
