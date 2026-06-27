from typing import Any, List, Optional
from uuid import UUID
import json

from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import os
import shutil

from app.db.session import get_db
from app.schemas.interview import Interview, InterviewCreate, InterviewUpdate
from app.models.user import User, UserRole
from app.models.candidate import Candidate as CandidateModel
from app.services.interview_service import interview_service
from app.services.ai_agent_service import ai_agent_service
from app.services.candidate_service import candidate_service
from app.dependencies import get_current_active_recruiter, get_current_active_user
from app.core.exceptions import NotFoundException, ServiceUnavailableException
from app.schemas.ai_agent import AIInterviewStartResponse, AIInterviewAnswerResponse, MockInterviewStartRequest
from app.schemas.candidate import CandidateCreate

router = APIRouter()

# Temporary directory for uploaded audio files
TEMP_UPLOAD_DIR = "temp_uploads"
if not os.path.exists(TEMP_UPLOAD_DIR):
    os.makedirs(TEMP_UPLOAD_DIR)

@router.get("/", response_model=List[Interview])
async def read_interviews(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Retrieve interviews.
    """
    interviews = await interview_service.get_interviews(db, skip=skip, limit=limit)
    return interviews

@router.post("/", response_model=Interview, status_code=status.HTTP_201_CREATED)
async def create_interview(
    interview_in: InterviewCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Create new interview.
    """
    new_interview = await interview_service.create_interview(db, interview_in=interview_in, creator_id=current_user.id)
    return new_interview

@router.get("/{interview_id}", response_model=Interview)
async def read_interview_by_id(
    interview_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Get a specific interview by ID.
    """
    interview = await interview_service.get_interview(db, interview_id=interview_id)
    if not interview:
        raise NotFoundException(detail="Interview not found")
    return interview

@router.put("/{interview_id}", response_model=Interview)
async def update_interview(
    interview_id: UUID,
    interview_in: InterviewUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Update an interview.
    """
    interview = await interview_service.get_interview(db, interview_id=interview_id)
    if not interview:
        raise NotFoundException(detail="Interview not found")
    
    updated_interview = await interview_service.update_interview(db, db_interview=interview, interview_in=interview_in)
    return updated_interview

@router.delete("/{interview_id}", response_model=Interview)
async def delete_interview(
    interview_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Delete an interview.
    """
    interview = await interview_service.get_interview(db, interview_id=interview_id)
    if not interview:
        raise NotFoundException(detail="Interview not found")
    
    deleted_interview = await interview_service.delete_interview(db, interview_id=interview_id)
    return deleted_interview

# --- AI Interview Specific Endpoints ---

@router.post("/{interview_id}/ai/start", response_model=AIInterviewStartResponse)
async def start_ai_interview(
    interview_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_recruiter),
) -> Any:
    """
    Starts an AI-driven interview session for a given interview.
    Returns the first question and its audio URL.
    """
    interview = await interview_service.get_interview(db, interview_id=interview_id)
    if not interview:
        raise NotFoundException(detail="Interview not found.")
    
    if not interview.candidate_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Interview must be linked to a candidate.")

    try:
        result = await ai_agent_service.start_ai_interview(
            db,
            interview_id=interview.id,
            candidate_id=interview.candidate_id,
            creator_id=current_user.id,
            interview_topic=interview.title or interview.description or "technical interview",
            interview_type=interview.interview_type,
            target_difficulty=interview.difficulty, # Assuming difficulty is on the interview object
        )
        response_model = AIInterviewStartResponse.model_validate(result)
        return response_model.model_dump(mode="json")
    except Exception as e:
        raise ServiceUnavailableException(detail=f"Failed to start AI interview: {e}")


@router.post("/mock/start", response_model=AIInterviewStartResponse)
async def start_mock_interview(
    skill: str = Form(...),
    designation: str = Form(...),
    experience_level: str = Form(...),
    skills: Optional[str] = Form(None),
    description: str = Form(""),
    difficulty: Optional[int] = Form(None),
    resume: Optional[UploadFile] = File(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Starts a mock interview focused on a user-specified skill and experience level.
    This creates a real interview record but keeps question generation constrained to the requested domain.
    """
    if resume and resume.filename:
        resume_text = None
        resume_filename = resume.filename
        try:
            contents = await resume.read()
            resume_text = contents.decode("utf-8", errors="ignore")[:8000]
        finally:
            await resume.close()
    else:
        resume_text = None
        resume_filename = None

    skills_list = []
    if skills:
        try:
            parsed_skills = json.loads(skills)
            if isinstance(parsed_skills, list):
                skills_list = [str(item) for item in parsed_skills if str(item).strip()]
            else:
                skills_list = [part.strip() for part in skills.split(",") if part.strip()]
        except Exception:
            skills_list = [part.strip() for part in skills.split(",") if part.strip()]

    payload = MockInterviewStartRequest(
        skill=skill,
        designation=designation,
        experience_level=experience_level,
        skills=skills_list,
        description=description,
        difficulty=difficulty,
        resume_text=resume_text,
        resume_filename=resume_filename,
        # Reverted: question_audio_base64 should not be passed from the request
    )

    candidate = await candidate_service.get_candidate_by_email(db, email=current_user.email)
    if not candidate:
        name_parts = (current_user.full_name or current_user.email).split(" ", 1)
        first_name = name_parts[0] if name_parts else "Candidate"
        last_name = name_parts[1] if len(name_parts) > 1 else "User"
        candidate = await candidate_service.create_candidate(
            db,
            candidate_in=CandidateCreate(
                first_name=first_name,
                last_name=last_name,
                email=current_user.email,
                phone_number=None,
                resume_url=None,
                status="new",
            ),
            created_by_id=current_user.id,
        )

    try:
        result = await ai_agent_service.start_mock_interview(
            db=db,
            creator_id=current_user.id,
            candidate_id=candidate.id,
            payload=payload,
            resume_summary=resume_text,
        )
        response_model = AIInterviewStartResponse.model_validate(result)
        return response_model.model_dump(mode="json")
    except Exception as e:
        raise ServiceUnavailableException(detail=f"Failed to start mock interview: {e}")

@router.post("/{interview_id}/ai/submit_answer", response_model=AIInterviewAnswerResponse)
async def submit_ai_interview_answer(
    interview_id: UUID,
    audio_file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Submits a candidate's audio answer for an AI interview.
    Returns the AI's evaluation and the next question (text and audio URL).
    """
    interview = await interview_service.get_interview(db, interview_id=interview_id)
    if not interview:
        raise NotFoundException(detail="Interview not found.")

    # Recruiter/admin can submit for any interview; candidates can submit only for their own profile.
    is_privileged_user = current_user.is_superuser or current_user.role in [UserRole.RECRUITER, UserRole.ADMIN]
    if not is_privileged_user:
        result = await db.execute(select(CandidateModel).where(CandidateModel.id == interview.candidate_id))
        interview_candidate = result.scalar_one_or_none()
        if not interview_candidate or interview_candidate.email.lower() != current_user.email.lower():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only submit answers for your own interview.",
            )

    # Save the uploaded audio file temporarily
    temp_audio_path = os.path.join(TEMP_UPLOAD_DIR, f"{interview_id}_{audio_file.filename}")
    try:
        with open(temp_audio_path, "wb") as buffer:
            shutil.copyfileobj(audio_file.file, buffer)

        result = await ai_agent_service.process_candidate_answer(db, interview_id, temp_audio_path)
        return AIInterviewAnswerResponse(**result)
    except ValueError as ve:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(ve))
    except Exception as e:
        raise ServiceUnavailableException(detail=f"Failed to process AI interview answer: {e}")
    finally:
        if os.path.exists(temp_audio_path):
            os.remove(temp_audio_path)