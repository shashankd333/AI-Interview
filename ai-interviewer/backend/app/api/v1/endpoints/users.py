from typing import Any, List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.user import User, UserCreate, UserUpdate
from app.services.user_service import user_service
from app.dependencies import get_current_active_superuser, get_current_active_user
from app.core.exceptions import NotFoundException

router = APIRouter()

@router.get("/", response_model=List[User])
async def read_users(
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 100,
    current_user: User = Depends(get_current_active_superuser), # Requires superuser
) -> Any:
    """
    Retrieve users.
    """
    users = await user_service.get_users(db, skip=skip, limit=limit)
    return users

@router.post("/", response_model=User, status_code=status.HTTP_201_CREATED)
async def create_user(
    user_in: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser), # Requires superuser
) -> Any:
    """
    Create new user.
    """
    user = await user_service.get_user_by_email(db, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The user with this email already exists in the system.",
        )
    new_user = await user_service.create_user(db, user_in=user_in)
    return new_user

@router.get("/{user_id}", response_model=User)
async def read_user_by_id(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser), # Requires superuser
) -> Any:
    """
    Get a specific user by ID.
    """
    user = await user_service.get_user(db, user_id=user_id)
    if not user:
        raise NotFoundException(detail="User not found")
    return user

@router.put("/{user_id}", response_model=User)
async def update_user(
    user_id: UUID,
    user_in: UserUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser), # Requires superuser
) -> Any:
    """
    Update a user.
    """
    user = await user_service.get_user(db, user_id=user_id)
    if not user:
        raise NotFoundException(detail="User not found")
    
    updated_user = await user_service.update_user(db, db_user=user, user_in=user_in)
    return updated_user

@router.delete("/{user_id}", response_model=User)
async def delete_user(
    user_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_superuser), # Requires superuser
) -> Any:
    """
    Delete a user.
    """
    user = await user_service.get_user(db, user_id=user_id)
    if not user:
        raise NotFoundException(detail="User not found")
    
    deleted_user = await user_service.delete_user(db, user_id=user_id)
    return deleted_user
