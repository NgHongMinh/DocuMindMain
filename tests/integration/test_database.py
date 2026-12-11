from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy import insert, select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine

from documind.core.config import Settings
from documind.db.session import create_engine, create_session_factory
from documind.documents.models import Document, DocumentStatus, DocumentType
from documind.main import create_app


@pytest.fixture
def settings(migrated_database: str) -> Settings:
    return Settings(_env_file=None, database_url=migrated_database)


@pytest.fixture
async def engine(settings: Settings) -> AsyncIterator[AsyncEngine]:
    engine = create_engine(settings)
    yield engine
    await engine.dispose()


@pytest.mark.anyio
async def test_ready_returns_ok_against_real_database(settings: Settings) -> None:
    app = create_app(settings)
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.get("/health/ready")
    finally:
        await app.state.engine.dispose()

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {"database": "ok"}}


@pytest.mark.anyio
async def test_ready_returns_503_when_database_rejects_connection(settings: Settings) -> None:
    missing = make_url(settings.database_url).set(database="documind_missing_test")
    app = create_app(
        settings.model_copy(update={"database_url": missing.render_as_string(hide_password=False)})
    )
    transport = httpx.ASGITransport(app=app)
    try:
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            response = await client.get("/health/ready")
    finally:
        await app.state.engine.dispose()

    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "checks": {"database": "unavailable"}}


@pytest.mark.anyio
async def test_document_round_trip_applies_defaults(engine: AsyncEngine) -> None:
    factory = create_session_factory(engine)

    async with factory() as session, session.begin():
        document = Document(title="Labour Code", doc_type=DocumentType.LAW)
        session.add(document)
        await session.flush()

        stored = await session.scalar(
            select(Document)
            .where(Document.id == document.id)
            .execution_options(populate_existing=True)
        )

        assert stored is not None
        assert stored.doc_type is DocumentType.LAW
        assert stored.status is DocumentStatus.PENDING
        assert stored.source_format is None
        assert stored.created_at.tzinfo is not None
        assert stored.updated_at == stored.created_at
        assert stored.deleted_at is None

        await session.rollback()


@pytest.mark.anyio
async def test_server_defaults_fill_rows_inserted_without_orm(engine: AsyncEngine) -> None:
    async with engine.connect() as connection:
        transaction = await connection.begin()
        try:
            result = await connection.execute(
                insert(Document)
                .values(title="Decree 13", doc_type=DocumentType.DECREE)
                .returning(Document.id, Document.status)
            )
            row = result.one()
        finally:
            await transaction.rollback()

    assert row.id is not None
    assert row.status == DocumentStatus.PENDING
