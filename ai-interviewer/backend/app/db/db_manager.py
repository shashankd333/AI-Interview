"""
Database Management Utility
Similar to JPA's schema management tools
"""
import asyncio
import logging
from sqlalchemy import text
from app.db.session import engine, create_db_and_tables, drop_all_tables
from app.db.base import Base
from app.core.config import settings

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Log the configured database URLs
logger.info(f"Configured DATABASE_URL: {settings.DATABASE_URL}")
logger.info(f"Configured ASYNC_DATABASE_URL: {settings.ASYNC_DATABASE_URL}")


async def init_db():
    """Initialize database with tables based on DDL_AUTO setting"""
    logger.info("Initializing database...")
    await create_db_and_tables()
    logger.info("Database initialization complete.")


async def reset_db():
    """Drop all tables and recreate them (WARNING: Data loss!)"""
    logger.warning("⚠️  RESETTING DATABASE - ALL DATA WILL BE LOST! ⚠️")
    await drop_all_tables()
    logger.info("Creating fresh tables...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database reset complete.")


async def show_tables():
    """Display all tables in the database"""
    async with engine.connect() as conn:
        result = await conn.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public'
            ORDER BY table_name;
        """))
        tables = result.fetchall()

        if tables:
            logger.info("Tables in database:")
            for table in tables:
                logger.info(f"  - {table[0]}")
        else:
            logger.info("No tables found in database.")

        return [table[0] for table in tables]


async def show_table_info(table_name: str):
    """Display columns for a specific table"""
    async with engine.connect() as conn:
        result = await conn.execute(text(f"""
            SELECT column_name, data_type, is_nullable
            FROM information_schema.columns
            WHERE table_name = '{table_name}'
            ORDER BY ordinal_position;
        """))
        columns = result.fetchall()

        if columns:
            logger.info(f"Columns in table '{table_name}':")
            for col in columns:
                nullable = "NULL" if col[2] == "YES" else "NOT NULL"
                logger.info(f"  - {col[0]}: {col[1]} ({nullable})")
        else:
            logger.warning(f"Table '{table_name}' not found.")


async def validate_schema():
    """Validate that all models have corresponding tables"""
    logger.info("Validating schema...")

    async with engine.connect() as conn:
        result = await conn.execute(text("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_schema = 'public';
        """))
        db_tables = {table[0] for table in result.fetchall()}

    model_tables = set(Base.metadata.tables.keys())

    missing_in_db = model_tables - db_tables
    extra_in_db = db_tables - model_tables

    if missing_in_db:
        logger.error(f"❌ Missing tables in database: {missing_in_db}")
    else:
        logger.info("✅ All model tables exist in database")

    if extra_in_db:
        logger.warning(f"⚠️  Extra tables in database (not in models): {extra_in_db}")

    return len(missing_in_db) == 0


async def check_connection():
    """Test database connection"""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        logger.info("✅ Database connection successful!")
        logger.info(f"Database URL: {settings.DATABASE_URL}") # Changed to print full URL
        return True
    except Exception as e:
        logger.error(f"❌ Database connection failed: {e}")
        return False


# CLI Commands
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("""
Database Manager - Usage:

  python -m app.db.db_manager <command>

Commands:
  init            Initialize database (respects DDL_AUTO setting)
  reset           Drop and recreate all tables (⚠️  DATA LOSS!)
  tables          Show all tables in database
  info <table>    Show columns for a specific table
  validate        Validate schema matches models
  check           Test database connection

Examples:
  python -m app.db.db_manager init
  python -m app.db.db_manager tables
  python -m app.db.db_manager info users
  python -m app.db.db_manager validate
        """)
        sys.exit(1)

    command = sys.argv[1].lower()

    if command == "init":
        asyncio.run(init_db())
    elif command == "reset":
        confirm = input("⚠️  This will DELETE ALL DATA! Type 'yes' to confirm: ")
        if confirm.lower() == "yes":
            asyncio.run(reset_db())
        else:
            print("Reset cancelled.")
    elif command == "tables":
        asyncio.run(show_tables())
    elif command == "info":
        if len(sys.argv) < 3:
            print("Error: Please specify table name")
            print("Usage: python -m app.db.db_manager info <table_name>")
            sys.exit(1)
        asyncio.run(show_table_info(sys.argv[2]))
    elif command == "validate":
        result = asyncio.run(validate_schema())
        sys.exit(0 if result else 1)
    elif command == "check":
        result = asyncio.run(check_connection())
        sys.exit(0 if result else 1)
    else:
        print(f"Unknown command: {command}")
        print("Run without arguments to see available commands.")
        sys.exit(1)