from typing import AsyncGenerator
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User, UserRole
from app.services.auth_service import auth_service
from app.core.exceptions import AuthError, InactiveUserException

# OAuth2PasswordBearer is used for handling JWT tokens in the Authorization header
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

async def get_current_user(
    db: AsyncSession = Depends(get_db), token: str = Depends(oauth2_scheme)
) -> User:
    """
    Dependency to get the current authenticated user from the JWT token.
    """
    user = await auth_service.get_current_user(db, token)
    return user

async def get_current_active_user(current_user: User = Depends(get_current_user)) -> User:
    """
    Dependency to get the current active authenticated user.
    """
    if not current_user.is_active:
        raise InactiveUserException()
    return current_user

async def get_current_active_superuser(current_user: User = Depends(get_current_active_user)) -> User:
    """
    Dependency to get the current active superuser.
    """
    if not current_user.is_superuser:
        raise AuthError("The user doesn't have enough privileges (superuser required)")
    return current_user

async def get_current_active_recruiter(current_user: User = Depends(get_current_active_user)) -> User:
    """
    Dependency to get the current active recruiter or admin user.
    """
    if current_user.role not in [UserRole.RECRUITER, UserRole.ADMIN] and not current_user.is_superuser:
        raise AuthError(
            f"Access denied. This endpoint requires RECRUITER or ADMIN role. "
            f"Your current role is: {current_user.role}. "
            f"Use POST /api/v1/auth/promote-to-recruiter to upgrade your account."
        )
    return current_user

async def get_current_active_candidate(current_user: User = Depends(get_current_user)) -> User:
    """
    Dependency to get the current active candidate user.
    """
    if current_user.role != UserRole.CANDIDATE and not current_user.is_superuser:
        raise AuthError("The user doesn't have enough privileges (candidate required)")
    return current_user

# You can also define dependencies for services if they have complex initialization
# For now, we'll import service instances directly where needed, but this is where
# you'd put factory functions if services needed DB sessions or other dependencies
# injected at their creation.
