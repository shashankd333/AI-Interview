from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from jose import jwt, JWTError
from passlib.context import CryptContext
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import (
    AuthError,
    CredentialsException,
    InactiveUserException,
    InvalidTokenException,
)
from app.crud.user import user as crud_user
from app.models.user import User
from app.schemas.token import TokenPayload

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthService:
    def __init__(self):
        self.SECRET_KEY = settings.SECRET_KEY
        self.ALGORITHM = settings.ALGORITHM
        self.ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES

    def verify_password(self, plain_password: str, hashed_password: str) -> bool:
        """
        Verifies if a plain password matches a hashed password.
        """
        return pwd_context.verify(plain_password, hashed_password)

    def get_password_hash(self, password: str) -> str:
        """
        Hashes a plain password.
        """
        return pwd_context.hash(password)

    def create_access_token(self, *, subject: UUID, expires_delta: Optional[timedelta] = None) -> str:
        """
        Creates a JWT access token.
        """
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=self.ACCESS_TOKEN_EXPIRE_MINUTES)

        # Convert datetime to Unix timestamp (integer) for JWT
        expire_timestamp = int(expire.timestamp())
        to_encode = TokenPayload(exp=expire_timestamp, sub=str(subject)).model_dump()
        encoded_jwt = jwt.encode(to_encode, self.SECRET_KEY, algorithm=self.ALGORITHM)
        return encoded_jwt

    async def authenticate_user(self, db: AsyncSession, email: str, password: str) -> Optional[User]:
        """
        Authenticates a user by email and password.
        """
        user = await crud_user.get_by_email(db, email=email)
        if not user or not self.verify_password(password, user.hashed_password):
            raise CredentialsException()
        if not user.is_active:
            raise InactiveUserException()
        return user

    async def get_current_user(self, db: AsyncSession, token: str) -> User:
        """
        Retrieves the current authenticated user from a JWT token.
        """
        try:
            payload = jwt.decode(token, self.SECRET_KEY, algorithms=[self.ALGORITHM])
            token_data = TokenPayload(**payload)
        except jwt.ExpiredSignatureError:
            raise InvalidTokenException(detail="Token has expired. Please login again.")
        except jwt.JWTClaimsError:
            raise InvalidTokenException(detail="Invalid token claims. Please login again.")
        except JWTError as e:
            raise InvalidTokenException(detail=f"Invalid token: {str(e)}. Please login again.")

        user = await crud_user.get(db, id=UUID(token_data.sub))
        if not user:
            raise CredentialsException(detail="User not found. The user may have been deleted.")
        if not user.is_active:
            raise InactiveUserException()
        return user

    async def get_current_active_user(self, db: AsyncSession, token: str) -> User:
        """
        Retrieves the current active authenticated user.
        """
        user = await self.get_current_user(db, token)
        if not user.is_active:
            raise InactiveUserException()
        return user

    async def get_current_active_superuser(self, db: AsyncSession, token: str) -> User:
        """
        Retrieves the current active superuser.
        """
        user = await self.get_current_user(db, token)
        if not user.is_superuser:
            raise AuthError("The user doesn't have enough privileges")
        return user

    async def get_current_active_recruiter(self, db: AsyncSession, token: str) -> User:
        """
        Retrieves the current active recruiter or admin user.
        """
        user = await self.get_current_user(db, token)
        if user.role not in ["recruiter", "admin"] and not user.is_superuser:
            raise AuthError("The user doesn't have enough privileges")
        return user

auth_service = AuthService()
