from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.transcript import Transcript, TranscriptCreate, TranscriptUpdate
from app.models.user import User
from app.crud.transcript import transcript as crud_transcript
from app.dependencies import get_current_active_recruiter
from app.core.exceptions import NotFoundException

router = APIRouter()

@router.get("/", response_model=List[Transcript])
async def read_transcripts(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
    interview_id: UUID = None, # Optional filter by interview_id
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Retrieve transcripts. Can be filtered by interview_id.
    """
    # For now, CRUDBase.get_multi doesn't support filtering.
    # A more robust solution would involve adding filter capabilities to CRUDBase
    # or creating a custom method in crud_transcript.
    if interview_id:
        # Placeholder for filtered retrieval
        # In a real app, you'd implement a method like crud_transcript.get_by_interview_id
        # For now, we'll fetch all and filter in memory (not efficient for large datasets)
        all_transcripts = await crud_transcript.get_multi(db)
        transcripts = [t for t in all_transcripts if t.interview_id == interview_id]
    else:
        transcripts = await crud_transcript.get_multi(db, skip=skip, limit=limit)
    return transcripts

@router.post("/", response_model=Transcript, status_code=status.HTTP_201_CREATED)
async def create_transcript(
    transcript_in: TranscriptCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter), # Or AI system user
) -> Any:
    """
    Create new transcript entry.
    """
    new_transcript = await crud_transcript.create(db, obj_in=transcript_in)
    return new_transcript

@router.get("/{transcript_id}", response_model=Transcript)
async def read_transcript_by_id(
    transcript_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Get a specific transcript by ID.
    """
    transcript = await crud_transcript.get(db, id=transcript_id)
    if not transcript:
        raise NotFoundException(detail="Transcript not found")
    return transcript

@router.put("/{transcript_id}", response_model=Transcript)
async def update_transcript(
    transcript_id: UUID,
    transcript_in: TranscriptUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Update a transcript.
    """
    transcript = await crud_transcript.get(db, id=transcript_id)
    if not transcript:
        raise NotFoundException(detail="Transcript not found")
    
    updated_transcript = await crud_transcript.update(db, db_obj=transcript, obj_in=transcript_in)
    return updated_transcript

@router.delete("/{transcript_id}", response_model=Transcript)
async def delete_transcript(
    transcript_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Delete a transcript.
    """
    transcript = await crud_transcript.get(db, id=transcript_id)
    if not transcript:
        raise NotFoundException(detail="Transcript not found")
    
    deleted_transcript = await crud_transcript.remove(db, id=transcript_id)
    return deleted_transcript
