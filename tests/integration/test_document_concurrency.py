import asyncio
import uuid
from collections.abc import AsyncIterator, Callable, Coroutine
from typing import Any

import pytest
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from documind.core.errors import NotFoundError
from documind.db.session import create_session_factory
from documind.documents.models import Document, DocumentType
from documind.documents.repository import SqlAlchemyDocumentRepository
from documind.documents.schemas import DocumentUpdate
from documind.documents.service import DocumentService

pytestmark = pytest.mark.anyio


@pytest.fixture
async def engine(migrated_database: str) -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(migrated_database)
    yield engine
    await engine.dispose()


@pytest.fixture
async def committed_document(engine: AsyncEngine) -> AsyncIterator[uuid.UUID]:
    factory = create_session_factory(engine)
    async with factory() as session:
        document = Document(title="Contested", doc_type=DocumentType.CONTRACT)
        session.add(document)
        await session.commit()
        document_id = document.id
    yield document_id
    async with engine.begin() as connection:
        await connection.execute(delete(Document).where(Document.id == document_id))


def _service(session: AsyncSession) -> DocumentService:
    return DocumentService(SqlAlchemyDocumentRepository(session), session)


async def _run_while_row_is_being_deleted(
    engine: AsyncEngine,
    document_id: uuid.UUID,
    operation: Callable[[DocumentService], Coroutine[Any, Any, object]],
) -> None:
    factory = create_session_factory(engine)
    async with factory() as deleting, factory() as competing:
        repository = SqlAlchemyDocumentRepository(deleting)
        locked = await repository.get_for_update(document_id)
        assert locked is not None
        await repository.soft_delete(locked)

        task = asyncio.create_task(operation(_service(competing)))
        await asyncio.sleep(0.2)
        assert not task.done()

        await deleting.commit()
        with pytest.raises(NotFoundError):
            await task


async def test_update_waits_for_concurrent_delete_and_then_reports_not_found(
    engine: AsyncEngine, committed_document: uuid.UUID
) -> None:
    await _run_while_row_is_being_deleted(
        engine,
        committed_document,
        lambda service: service.update(committed_document, DocumentUpdate(title="Too late")),
    )

    async with create_session_factory(engine)() as session:
        stored = await session.get(Document, committed_document)
    assert stored is not None
    assert stored.title == "Contested"
    assert stored.deleted_at is not None


async def test_second_concurrent_delete_reports_not_found(
    engine: AsyncEngine, committed_document: uuid.UUID
) -> None:
    await _run_while_row_is_being_deleted(
        engine, committed_document, lambda service: service.delete(committed_document)
    )
