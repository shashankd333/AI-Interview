from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import inspect, text

from app.db.session import engine

router = APIRouter()


@router.get("/connection")
async def database_connection() -> Any:
    """Check whether the application can connect to the database."""
    try:
        async with engine.connect() as conn:
            version_result = await conn.execute(text("SELECT version()"))
            database_result = await conn.execute(text("SELECT current_database()"))
            version = version_result.scalar_one()
            database_name = database_result.scalar_one()

        return {
            "connected": True,
            "database": database_name,
            "version": version,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Database connection failed: {exc}",
        ) from exc


@router.get("/tables")
async def list_tables(schema: str = Query(default="public")) -> Any:
    """List all tables in the selected database schema."""
    try:
        async with engine.connect() as conn:
            table_names = await conn.run_sync(
                lambda sync_conn: inspect(sync_conn).get_table_names(schema=schema)
            )

        return {
            "schema": schema,
            "count": len(table_names),
            "tables": table_names,
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to list tables: {exc}",
        ) from exc


@router.get("/tables/{table_name}")
async def table_details(table_name: str, schema: str = Query(default="public")) -> Any:
    """Return column and index information for one table."""
    try:
        async with engine.connect() as conn:
            def _inspect(sync_conn):
                inspector = inspect(sync_conn)
                tables = inspector.get_table_names(schema=schema)
                if table_name not in tables:
                    return None

                columns = inspector.get_columns(table_name, schema=schema)
                primary_key = inspector.get_pk_constraint(table_name, schema=schema)
                foreign_keys = inspector.get_foreign_keys(table_name, schema=schema)
                indexes = inspector.get_indexes(table_name, schema=schema)

                return {
                    "schema": schema,
                    "table_name": table_name,
                    "columns": [
                        {
                            "name": column["name"],
                            "type": str(column["type"]),
                            "nullable": bool(column.get("nullable", True)),
                            "default": column.get("default"),
                        }
                        for column in columns
                    ],
                    "primary_key": primary_key,
                    "foreign_keys": foreign_keys,
                    "indexes": indexes,
                }

            details = await conn.run_sync(_inspect)

        if details is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Table '{table_name}' was not found in schema '{schema}'.",
            )

        return details
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Unable to inspect table '{table_name}': {exc}",
        ) from exc


