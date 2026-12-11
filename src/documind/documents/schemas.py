import uuid
from datetime import date, datetime
from typing import Annotated, Any

from pydantic import BaseModel, BeforeValidator, ConfigDict, StringConstraints, field_validator
from pydantic.json_schema import SkipJsonSchema

from documind.documents.models import (
    TITLE_MAX_LENGTH,
    DocumentStatus,
    DocumentType,
    SourceFormat,
)


def _reject_numeric_date(value: Any) -> Any:
    if isinstance(value, int | float):
        raise ValueError("issued_date must be an ISO 8601 date string (YYYY-MM-DD)")
    return value


type Title = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=TITLE_MAX_LENGTH,
        pattern=r"^[^\x00]*$",
    ),
]
type IssuedDate = Annotated[date, BeforeValidator(_reject_numeric_date)]


class DocumentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    doc_type: DocumentType
    issued_date: IssuedDate | None = None


class DocumentUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title | SkipJsonSchema[None] = None
    doc_type: DocumentType | SkipJsonSchema[None] = None
    issued_date: IssuedDate | None = None

    @field_validator("title", "doc_type", mode="before")
    @classmethod
    def reject_null(cls, value: Any) -> Any:
        if value is None:
            raise ValueError("cannot be null")
        return value


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    doc_type: DocumentType
    source_format: SourceFormat | None
    issued_date: date | None
    status: DocumentStatus
    created_at: datetime
    updated_at: datetime
