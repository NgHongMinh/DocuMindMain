import uuid
from collections.abc import Sequence
from typing import Protocol

from documind.core.errors import NotFoundError
from documind.documents.models import Document
from documind.documents.repository import DocumentRepository
from documind.documents.schemas import DocumentCreate, DocumentUpdate


class Committer(Protocol):
    async def commit(self) -> None: ...


class DocumentService:
    def __init__(self, repository: DocumentRepository, transaction: Committer) -> None:
        self._repository = repository
        self._transaction = transaction

    async def create(self, data: DocumentCreate) -> Document:
        document = await self._repository.add(Document(**data.model_dump()))
        await self._transaction.commit()
        return document

    async def get(self, document_id: uuid.UUID) -> Document:
        return self._found(document_id, await self._repository.get(document_id))

    async def _get_for_update(self, document_id: uuid.UUID) -> Document:
        return self._found(document_id, await self._repository.get_for_update(document_id))

    @staticmethod
    def _found(document_id: uuid.UUID, document: Document | None) -> Document:
        if document is None:
            raise NotFoundError(f"Document {document_id} was not found.")
        return document

    async def list_recent(self, limit: int) -> Sequence[Document]:
        return await self._repository.list_recent(limit)

    async def update(self, document_id: uuid.UUID, data: DocumentUpdate) -> Document:
        document = await self._get_for_update(document_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(document, field, value)
        await self._transaction.commit()
        return document

    async def delete(self, document_id: uuid.UUID) -> None:
        document = await self._get_for_update(document_id)
        await self._repository.soft_delete(document)
        await self._transaction.commit()
