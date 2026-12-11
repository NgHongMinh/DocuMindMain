import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime

import pytest

from documind.core.errors import NotFoundError
from documind.documents.models import Document, DocumentType
from documind.documents.schemas import DocumentCreate, DocumentUpdate
from documind.documents.service import DocumentService

pytestmark = pytest.mark.anyio


class FakeDocumentRepository:
    def __init__(self) -> None:
        self.documents: dict[uuid.UUID, Document] = {}
        self.locked: list[uuid.UUID] = []

    async def add(self, document: Document) -> Document:
        document.id = uuid.uuid4()
        self.documents[document.id] = document
        return document

    async def get(self, document_id: uuid.UUID) -> Document | None:
        document = self.documents.get(document_id)
        if document is None or document.deleted_at is not None:
            return None
        return document

    async def get_for_update(self, document_id: uuid.UUID) -> Document | None:
        self.locked.append(document_id)
        return await self.get(document_id)

    async def list_recent(self, limit: int) -> Sequence[Document]:
        live = [doc for doc in self.documents.values() if doc.deleted_at is None]
        return live[::-1][:limit]

    async def soft_delete(self, document: Document) -> None:
        document.deleted_at = datetime.now(UTC)


class FakeCommitter:
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1


@pytest.fixture
def repository() -> FakeDocumentRepository:
    return FakeDocumentRepository()


@pytest.fixture
def committer() -> FakeCommitter:
    return FakeCommitter()


@pytest.fixture
def service(repository: FakeDocumentRepository, committer: FakeCommitter) -> DocumentService:
    return DocumentService(repository, committer)


async def _create(service: DocumentService, title: str = "Labour Code") -> Document:
    return await service.create(DocumentCreate(title=title, doc_type=DocumentType.LAW))


async def test_create_stores_document_and_commits_once(
    service: DocumentService, repository: FakeDocumentRepository, committer: FakeCommitter
) -> None:
    document = await service.create(
        DocumentCreate(
            title="Decree 13", doc_type=DocumentType.DECREE, issued_date=date(2023, 4, 17)
        )
    )

    assert repository.documents[document.id] is document
    assert document.title == "Decree 13"
    assert document.doc_type is DocumentType.DECREE
    assert document.issued_date == date(2023, 4, 17)
    assert committer.commits == 1


async def test_get_returns_existing_document(service: DocumentService) -> None:
    document = await _create(service)

    assert await service.get(document.id) is document


async def test_get_missing_document_raises_not_found(service: DocumentService) -> None:
    missing = uuid.uuid4()

    with pytest.raises(NotFoundError) as exc_info:
        await service.get(missing)

    assert exc_info.value.status_code == 404
    assert str(missing) in exc_info.value.detail


async def test_list_recent_delegates_limit(service: DocumentService) -> None:
    first = await _create(service, "First")
    second = await _create(service, "Second")
    await _create(service, "Third")

    recent = await service.list_recent(2)

    assert [doc.title for doc in recent] == ["Third", "Second"]
    assert first not in recent
    assert second in recent


async def test_update_changes_only_provided_fields(
    service: DocumentService, repository: FakeDocumentRepository, committer: FakeCommitter
) -> None:
    document = await _create(service)
    document.issued_date = date(2020, 1, 1)

    updated = await service.update(document.id, DocumentUpdate(title="Renamed"))

    assert updated is document
    assert updated.title == "Renamed"
    assert updated.doc_type is DocumentType.LAW
    assert updated.issued_date == date(2020, 1, 1)
    assert committer.commits == 2
    assert repository.locked == [document.id]


async def test_update_can_clear_issued_date(service: DocumentService) -> None:
    document = await _create(service)
    document.issued_date = date(2020, 1, 1)

    updated = await service.update(document.id, DocumentUpdate(issued_date=None))

    assert updated.issued_date is None


async def test_update_missing_document_raises_without_commit(
    service: DocumentService, committer: FakeCommitter
) -> None:
    with pytest.raises(NotFoundError):
        await service.update(uuid.uuid4(), DocumentUpdate(title="X"))

    assert committer.commits == 0


async def test_delete_soft_deletes_and_commits(
    service: DocumentService, repository: FakeDocumentRepository, committer: FakeCommitter
) -> None:
    document = await _create(service)

    await service.delete(document.id)

    assert repository.documents[document.id].deleted_at is not None
    assert committer.commits == 2
    assert repository.locked == [document.id]
    with pytest.raises(NotFoundError):
        await service.get(document.id)


async def test_delete_twice_raises_not_found(service: DocumentService) -> None:
    document = await _create(service)
    await service.delete(document.id)

    with pytest.raises(NotFoundError):
        await service.delete(document.id)
