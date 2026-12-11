import uuid
from collections.abc import Sequence
from typing import Protocol

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from documind.documents.models import Document


class DocumentRepository(Protocol):
    async def add(self, document: Document) -> Document: ...

    async def get(self, document_id: uuid.UUID) -> Document | None: ...

    async def get_for_update(self, document_id: uuid.UUID) -> Document | None: ...

    async def list_recent(self, limit: int) -> Sequence[Document]: ...

    async def soft_delete(self, document: Document) -> None: ...


class SqlAlchemyDocumentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, document: Document) -> Document:
        self._session.add(document)
        await self._session.flush()
        return document

    async def get(self, document_id: uuid.UUID) -> Document | None:
        result: Document | None = await self._session.scalar(self._select_live(document_id))
        return result

    async def get_for_update(self, document_id: uuid.UUID) -> Document | None:
        statement = self._select_live(document_id).with_for_update()
        result: Document | None = await self._session.scalar(statement)
        return result

    async def list_recent(self, limit: int) -> Sequence[Document]:
        statement = (
            select(Document)
            .where(Document.deleted_at.is_(None))
            .order_by(Document.created_at.desc(), Document.id.desc())
            .limit(limit)
        )
        result = await self._session.scalars(statement)
        return result.all()

    async def soft_delete(self, document: Document) -> None:
        document.deleted_at = func.now()
        await self._session.flush()

    @staticmethod
    def _select_live(document_id: uuid.UUID) -> Select[Document]:
        return select(Document).where(Document.id == document_id, Document.deleted_at.is_(None))
