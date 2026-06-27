from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.schemas.candidate import Candidate
from app.schemas.interview import Interview
from app.schemas.transcript import Transcript
from app.models.user import User
from app.models.candidate import Candidate as CandidateModel
from app.models.interview import Interview as InterviewModel
from app.models.transcript import Transcript as TranscriptModel
from app.dependencies import get_current_active_user
from app.core.exceptions import NotFoundException, ForbiddenException

router = APIRouter()

@router.get("/my-profile", response_model=Candidate)
async def get_my_candidate_profile(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get candidate profile for the current user (matched by email).
    This endpoint is for job applicants to view their own profile.
    """
    # Find candidate profile by matching email
    result = await db.execute(
        select(CandidateModel).where(CandidateModel.email == current_user.email)
    )
    candidate = result.scalar_one_or_none()

    if not candidate:
        raise NotFoundException(
            detail=f"No candidate profile found for {current_user.email}. "
                   f"Your recruiter needs to create a candidate profile for you."
        )

    return candidate


@router.get("/my-interviews", response_model=List[Interview])
async def get_my_interviews(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get all interviews for the current user's candidate profile.
    This endpoint is for job applicants to view their scheduled interviews.
    """
    # First, find the candidate profile
    result = await db.execute(
        select(CandidateModel).where(CandidateModel.email == current_user.email)
    )
    candidate = result.scalar_one_or_none()

    if not candidate:
        raise NotFoundException(
            detail=f"No candidate profile found for {current_user.email}. "
                   f"Your recruiter needs to create a candidate profile for you first."
        )

    # Get all interviews for this candidate
    result = await db.execute(
        select(InterviewModel).where(InterviewModel.candidate_id == candidate.id)
    )
    interviews = result.scalars().all()

    return interviews


@router.get("/my-interviews/{interview_id}", response_model=Interview)
async def get_my_interview_details(
    interview_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get details of a specific interview if it belongs to the current user.
    This endpoint is for job applicants to view their interview details.
    """
    # Get the interview
    result = await db.execute(
        select(InterviewModel).where(InterviewModel.id == interview_id)
    )
    interview = result.scalar_one_or_none()

    if not interview:
        raise NotFoundException(detail="Interview not found")

    # Get the candidate profile
    result = await db.execute(
        select(CandidateModel).where(CandidateModel.email == current_user.email)
    )
    candidate = result.scalar_one_or_none()

    if not candidate:
        raise NotFoundException(
            detail="No candidate profile found for your account"
        )

    # Check if the interview belongs to this candidate
    if interview.candidate_id != candidate.id:
        raise ForbiddenException(
            detail="You can only view your own interviews"
        )

    return interview


@router.get("/my-interviews/{interview_id}/transcripts", response_model=List[Transcript])
async def get_my_interview_transcripts(
    interview_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get transcripts for a specific interview if it belongs to the current user.
    This endpoint is for job applicants to view their interview transcripts.
    """
    # Get the interview
    result = await db.execute(
        select(InterviewModel).where(InterviewModel.id == interview_id)
    )
    interview = result.scalar_one_or_none()

    if not interview:
        raise NotFoundException(detail="Interview not found")

    # Get the candidate profile
    result = await db.execute(
        select(CandidateModel).where(CandidateModel.email == current_user.email)
    )
    candidate = result.scalar_one_or_none()

    if not candidate:
        raise NotFoundException(
            detail="No candidate profile found for your account"
        )

    # Check if the interview belongs to this candidate
    if interview.candidate_id != candidate.id:
        raise ForbiddenException(
            detail="You can only view transcripts from your own interviews"
        )

    # Get transcripts for this interview
    result = await db.execute(
        select(TranscriptModel).where(TranscriptModel.interview_id == interview_id)
    )
    transcripts = result.scalars().all()

    return transcripts


@router.get("/status", response_model=dict)
async def get_candidate_status(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get summary status for the current candidate.
    Shows if they have a profile, how many interviews, etc.
    """
    # Find candidate profile
    result = await db.execute(
        select(CandidateModel).where(CandidateModel.email == current_user.email)
    )
    candidate = result.scalar_one_or_none()

    if not candidate:
        return {
            "has_profile": False,
            "message": "No candidate profile found. Your recruiter needs to create one for you.",
            "total_interviews": 0,
            "status": None
        }

    # Count interviews
    result = await db.execute(
        select(InterviewModel).where(InterviewModel.candidate_id == candidate.id)
    )
    interviews = result.scalars().all()

    return {
        "has_profile": True,
        "candidate_id": str(candidate.id),
        "full_name": f"{candidate.first_name} {candidate.last_name}",
        "email": candidate.email,
        "status": candidate.status,
        "total_interviews": len(interviews),
        "interviews": [
            {
                "id": str(interview.id),
                "title": interview.title,
                "scheduled_at": interview.scheduled_at,
                "status": interview.status
            }
            for interview in interviews
        ]
    }

