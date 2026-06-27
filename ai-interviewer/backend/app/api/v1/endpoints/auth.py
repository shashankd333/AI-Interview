from datetime import timedelta
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordRequestForm, OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import CredentialsException
from app.db.session import get_db
from app.dependencies import get_current_active_user
from app.schemas.token import Token
from app.schemas.user import UserCreate, User
from app.services.auth_service import auth_service
from app.services.user_service import user_service

router = APIRouter()

@router.post("/login", response_model=Token)
async def login_access_token(
    db: AsyncSession = Depends(get_db), form_data: OAuth2PasswordRequestForm = Depends()
) -> Any:
    """
    OAuth2 compatible token login, get an access token for future requests.
    """
    user = await auth_service.authenticate_user(db, form_data.username, form_data.password)
    if not user:
        raise CredentialsException()
    
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return {
        "access_token": auth_service.create_access_token(
            subject=user.id, expires_delta=access_token_expires
        ),
        "token_type": "bearer",
    }

@router.post("/register", response_model=User, status_code=status.HTTP_201_CREATED)
async def register_user(
    user_in: UserCreate,
    db: AsyncSession = Depends(get_db)
) -> Any:
    """
    Register a new user.
    """
    user = await user_service.get_user_by_email(db, email=user_in.email)
    if user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The user with this email already exists in the system.",
        )
    new_user = await user_service.create_user(db, user_in=user_in)
    return new_user

@router.get("/me", response_model=User)
async def read_users_me(
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Get current authenticated user.
    """
    return current_user

@router.post("/promote-to-recruiter", response_model=User)
async def promote_to_recruiter(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Development endpoint: Promote current user to RECRUITER role.
    WARNING: In production, this should be restricted to admin users only.
    """
    from app.models.user import UserRole
    from app.schemas.user import UserUpdate
    
    if current_user.role == UserRole.RECRUITER or current_user.role == UserRole.ADMIN:
        return current_user
    
    # Update user role to RECRUITER
    user_update = UserUpdate(role=UserRole.RECRUITER)
    updated_user = await user_service.update_user(db, db_user=current_user, user_in=user_update)
    return updated_user


@router.post("/refresh", response_model=Token)
async def refresh_token(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
) -> Any:
    """
    Refresh access token for authenticated user.
    Use this if your token is about to expire or has expired.
    """
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    return {
        "access_token": auth_service.create_access_token(
            subject=current_user.id, expires_delta=access_token_expires
        ),
        "token_type": "bearer",
    }


@router.post("/debug-token", response_model=dict)
async def debug_token(
    token: Optional[str] = Depends(lambda: None),
) -> Any:
    """
    Debug endpoint: Decode token without validation to see what's wrong.
    WARNING: For development only!
    Pass token in Authorization header: Bearer YOUR_TOKEN
    """
    from fastapi import Request
    from jose import jwt
    from datetime import datetime
    
    # Get token from dependency injection
    from app.dependencies import oauth2_scheme

    async def get_optional_token(request: Request):
        """Extract token without raising error if missing"""
        try:
            auth_header = request.headers.get("Authorization", "")
            if auth_header.startswith("Bearer "):
                return auth_header[7:]
            return None
        except Exception:
            return None

    from fastapi import Request as Req
    from starlette.requests import Request as StarletteRequest

    # This is a simpler approach - just parse from the request
    # We'll make it work without complex dependency injection

    # For now, require token to be passed
    if not token:
        return {
            "error": "No token provided",
            "hint": "Include Authorization: Bearer YOUR_TOKEN header",
            "usage": "curl -X POST http://localhost/api/v1/auth/debug-token -H 'Authorization: Bearer YOUR_TOKEN'"
        }
    
    try:
        # Decode without verification first to see payload
        unverified = jwt.get_unverified_claims(token)
        
        # Check expiration
        exp_timestamp = unverified.get('exp')
        exp_datetime = None
        is_expired = None
        time_remaining = None

        if exp_timestamp:
            exp_datetime = datetime.fromtimestamp(exp_timestamp)
            is_expired = datetime.now() > exp_datetime
            time_remaining = exp_datetime - datetime.now()

        # Try to decode with verification
        try:
            verified = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
            token_valid = True
            error = None
        except jwt.ExpiredSignatureError:
            token_valid = False
            error = "Token has expired"
        except jwt.JWTError as e:
            token_valid = False
            error = f"JWT Error: {str(e)}"
        
        return {
            "token_valid": token_valid,
            "is_expired": is_expired,
            "time_remaining": str(time_remaining) if time_remaining else "N/A",
            "error": error,
            "user_id": unverified.get('sub'),
            "expires_at": str(exp_datetime) if exp_datetime else "N/A",
            "token_preview": f"{token[:30]}...{token[-20:]}",
            "hint": "If expired, use POST /auth/login to get a new token"
        }
    except Exception as e:
        return {
            "error": f"Failed to decode token: {str(e)}",
            "token_preview": f"{token[:30]}...{token[-20:] if len(token) > 40 else ''}",
            "hint": "Token format may be invalid"
        }

