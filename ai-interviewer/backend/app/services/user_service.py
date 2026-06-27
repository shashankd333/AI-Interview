from typing import List, Optional
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.user import user as crud_user
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate
from app.services.auth_service import auth_service

class UserService:
    async def get_user(self, db: AsyncSession, user_id: UUID) -> Optional[User]:
        return await crud_user.get(db, id=user_id)

    async def get_user_by_email(self, db: AsyncSession, email: str) -> Optional[User]:
        return await crud_user.get_by_email(db, email=email)

    async def get_users(self, db: AsyncSession, skip: int = 0, limit: int = 100) -> List[User]:
        return await crud_user.get_multi(db, skip=skip, limit=limit)

    async def create_user(self, db: AsyncSession, user_in: UserCreate) -> User:
        hashed_password = auth_service.get_password_hash(user_in.password)
        user_in_db = UserCreate(
            email=user_in.email,
            password=hashed_password, # Pass hashed password to CRUD
            full_name=user_in.full_name,
            is_active=user_in.is_active,
            is_superuser=user_in.is_superuser,
            role=user_in.role
        )
        # Manually set hashed_password for the model creation
        user_data = user_in.model_dump()
        user_data["hashed_password"] = hashed_password
        del user_data["password"] # Remove plain password

        return await crud_user.create(db, obj_in=user_data)

    async def update_user(self, db: AsyncSession, db_user: User, user_in: UserUpdate) -> User:
        if user_in.password:
            user_in.password = auth_service.get_password_hash(user_in.password)
        return await crud_user.update(db, db_obj=db_user, obj_in=user_in)

    async def delete_user(self, db: AsyncSession, user_id: UUID) -> Optional[User]:
        return await crud_user.remove(db, id=user_id)

user_service = UserService()
