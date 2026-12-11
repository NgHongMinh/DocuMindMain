import asyncio

from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

ENUM_TYPES = {"document_type", "source_format", "document_status"}


async def _schema_objects(url: str) -> tuple[set[str], set[str]]:
    engine = create_async_engine(url)
    try:
        async with engine.connect() as connection:
            tables = await connection.scalars(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )
            table_names = set(tables)
            types = await connection.scalars(
                text("SELECT typname FROM pg_type WHERE typname = ANY(:names)"),
                {"names": list(ENUM_TYPES)},
            )
            return table_names, set(types)
    finally:
        await engine.dispose()


def test_upgrade_creates_documents_schema(migrated_database: str) -> None:
    tables, types = asyncio.run(_schema_objects(migrated_database))

    assert {"documents", "alembic_version"} <= tables
    assert types == ENUM_TYPES


def test_downgrade_removes_everything_and_upgrade_runs_again(
    alembic_config: Config, migrated_database: str
) -> None:
    command.downgrade(alembic_config, "base")
    tables, types = asyncio.run(_schema_objects(migrated_database))

    assert "documents" not in tables
    assert types == set()

    command.upgrade(alembic_config, "head")
    tables, types = asyncio.run(_schema_objects(migrated_database))

    assert "documents" in tables
    assert types == ENUM_TYPES


def test_models_match_latest_migration(alembic_config: Config, migrated_database: str) -> None:
    command.check(alembic_config)
