import uuid
from collections.abc import Sequence
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from documind.core.errors import ErrorResponse
from documind.db.session import get_session
from documind.documents.models import Document
from documind.documents.repository import SqlAlchemyDocumentRepository
from documind.documents.schemas import DocumentCreate, DocumentRead, DocumentUpdate
from documind.documents.service import DocumentService

DEFAULT_LIST_LIMIT = 20
MAX_LIST_LIMIT = 100

router = APIRouter(prefix="/api/v1/documents", tags=["documents"])


def get_document_service(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> DocumentService:
    return DocumentService(SqlAlchemyDocumentRepository(session), session)


type DocumentServiceDep = Annotated[DocumentService, Depends(get_document_service)]

NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_404_NOT_FOUND: {"description": "Document not found", "model": ErrorResponse}
}
CREATED_RESPONSE: dict[int | str, dict[str, Any]] = {
    status.HTTP_201_CREATED: {
        "description": "Document created",
        "headers": {
            "Location": {
                "description": "URL of the created document",
                "schema": {"type": "string", "format": "uri"},
            }
        },
    }
}


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=DocumentRead,
    responses=CREATED_RESPONSE,
)
async def create_document(
    data: DocumentCreate,
    request: Request,
    response: Response,
    service: DocumentServiceDep,
) -> Document:
    document = await service.create(data)
    response.headers["Location"] = str(request.url_for("get_document", document_id=document.id))
    return document


@router.get("", response_model=list[DocumentRead])
async def list_documents(
    service: DocumentServiceDep,
    limit: Annotated[int, Query(ge=1, le=MAX_LIST_LIMIT)] = DEFAULT_LIST_LIMIT,
) -> Sequence[Document]:
    return await service.list_recent(limit)


@router.get("/{document_id}", response_model=DocumentRead, responses=NOT_FOUND_RESPONSE)
async def get_document(document_id: uuid.UUID, service: DocumentServiceDep) -> Document:
    return await service.get(document_id)


@router.patch("/{document_id}", response_model=DocumentRead, responses=NOT_FOUND_RESPONSE)
async def update_document(
    document_id: uuid.UUID, data: DocumentUpdate, service: DocumentServiceDep
) -> Document:
    return await service.update(document_id, data)


@router.delete(
    "/{document_id}", status_code=status.HTTP_204_NO_CONTENT, responses=NOT_FOUND_RESPONSE
)
async def delete_document(document_id: uuid.UUID, service: DocumentServiceDep) -> None:
    await service.delete(document_id)
