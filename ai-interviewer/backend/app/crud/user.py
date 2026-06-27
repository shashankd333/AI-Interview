import logging
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.crud.base import CRUDBase
from app.models.user import User
from app.schemas.user import UserCreate, UserUpdate

logger = logging.getLogger(__name__)

class CRUDUser(CRUDBase[User, UserCreate, UserUpdate]):
    async def get_by_email(self, db: AsyncSession, *, email: str) -> Optional[User]:
        """
        Retrieve a user by their email address.
        """
        stmt = select(self.model).where(self.model.email == email)
        result = await db.execute(stmt)
        return result.scalar_one_or_none()

    async def create(self, db: AsyncSession, *, obj_in: UserCreate | dict) -> User:
        """
        Create a new user.
        Note: Password hashing should happen in the service layer, not here.
        """
        if isinstance(obj_in, dict):
            obj_data = obj_in
        else:
            obj_data = obj_in.model_dump()

        logger.info(f"Attempting to create user with data: {obj_data.get('email')}")

        try:
            db_obj = self.model(**obj_data)
            db.add(db_obj)
            logger.info(f"User object added to session for email: {db_obj.email}")

            await db.commit()
            logger.info(f"Transaction committed for user email: {db_obj.email}")

            await db.refresh(db_obj)
            logger.info(f"User object refreshed from DB for email: {db_obj.email}, ID: {db_obj.id}")
            return db_obj
        except SQLAlchemyError as e:
            await db.rollback()
            logger.error(f"SQLAlchemyError during user creation for email {obj_data.get('email')}: {e}", exc_info=True)
            raise
        except Exception as e:
            await db.rollback()
            logger.error(f"Unexpected error during user creation for email {obj_data.get('email')}: {e}", exc_info=True)
            raise

    async def update(
        self, db: AsyncSession, *, db_obj: User, obj_in: UserUpdate
    ) -> User:
        """
        Update an existing user.
        """
        if isinstance(obj_in, dict):
            update_data = obj_in
        else:
            update_data = obj_in.model_dump(exclude_unset=True)

        # If password is being updated, it should already be hashed
        if "password" in update_data:
            del update_data["password"] # Ensure password field is not directly passed if it's not hashed

        return await super().update(db, db_obj=db_obj, obj_in=update_data)


user = CRUDUser(User)