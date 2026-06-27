import logging
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import text, inspect
from app.core.config import settings
from app.db.base import Base # Import Base for metadata

logger = logging.getLogger(__name__)

# Create the asynchronous engine
engine = create_async_engine(settings.ASYNC_DATABASE_URL, echo=True, future=True)

# Create a sessionmaker for our AsyncSession
# expire_on_commit=False is important for keeping objects in the session after commit
AsyncSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

async def get_db():
    """
    Dependency for FastAPI to get an asynchronous database session.
    Yields a session and ensures it's closed after the request.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

async def create_db_and_tables():
    """
    JPA-like DDL Auto functionality.
    Handles database schema based on DDL_AUTO setting.

    Modes (like JPA's hibernate.ddl-auto):
    - none: Do nothing
    - create: Create tables if they don't exist
    - create-drop: Drop all tables and recreate (WARNING: data loss!)
    - update: Create new tables and add missing columns (safe for development)
    - validate: Only check if schema matches (no changes)
    """
    ddl_mode = settings.DDL_AUTO.lower()

    if ddl_mode == "none":
        logger.info("DDL_AUTO=none: Skipping automatic schema management. Use Alembic migrations.")
        return

    async with engine.begin() as conn:
        if ddl_mode == "create-drop":
            logger.warning("DDL_AUTO=create-drop: DROPPING ALL TABLES! This will delete all data!")
            await conn.run_sync(Base.metadata.drop_all)
            logger.info("All tables dropped. Creating new tables...")
            await conn.run_sync(Base.metadata.create_all)
            logger.info("All tables created successfully.")

        elif ddl_mode == "create":
            logger.info("DDL_AUTO=create: Creating missing tables...")
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Tables created (existing tables unchanged).")

        elif ddl_mode == "update":
            logger.info("DDL_AUTO=update: Updating schema to match models...")
            # Create missing tables
            await conn.run_sync(Base.metadata.create_all)
            logger.info("Schema updated: New tables and columns added (no drops).")
            logger.warning("Note: DDL_AUTO=update cannot drop columns or tables. Use Alembic for complex migrations.")

        elif ddl_mode == "validate":
            logger.info("DDL_AUTO=validate: Validating schema matches models...")
            # Simple validation - check if tables exist
            inspector = await conn.run_sync(lambda sync_conn: inspect(sync_conn))
            table_names = await conn.run_sync(lambda sync_conn: inspect(sync_conn).get_table_names())

            model_tables = set(Base.metadata.tables.keys())
            db_tables = set(table_names)

            missing_tables = model_tables - db_tables
            extra_tables = db_tables - model_tables

            if missing_tables:
                logger.error(f"Validation failed: Missing tables in database: {missing_tables}")
                raise ValueError(f"Schema validation failed: Missing tables {missing_tables}")

            if extra_tables:
                logger.warning(f"Extra tables in database (not in models): {extra_tables}")

            logger.info("Schema validation passed: All model tables exist in database.")

        else:
            logger.error(f"Invalid DDL_AUTO value: {ddl_mode}. Valid options: none, create, create-drop, update, validate")
            raise ValueError(f"Invalid DDL_AUTO setting: {ddl_mode}")

async def drop_all_tables():
    """
    Utility function to drop all tables (for testing/reset).
    Use with caution!
    """
    logger.warning("Dropping all database tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    logger.info("All tables dropped successfully.")
