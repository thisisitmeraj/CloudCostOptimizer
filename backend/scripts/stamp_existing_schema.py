"""Validate an existing schema before marking the initial Alembic revision."""
import asyncio

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

import app.models  # noqa: F401
from app.core.database import Base, engine


def validate(connection):
    inspector = inspect(connection)
    for table in Base.metadata.sorted_tables:
        if not inspector.has_table(table.name):
            raise RuntimeError(f"Missing table: {table.name}")
        actual = {column["name"] for column in inspector.get_columns(table.name)}
        missing = set(table.columns.keys()) - actual
        if missing:
            raise RuntimeError(f"Missing columns in {table.name}: {sorted(missing)}")


async def main():
    try:
        async with engine.connect() as connection:
            await connection.run_sync(validate)
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
    command.stamp(Config("alembic.ini"), "head")
    print("Existing schema validated and stamped.")
