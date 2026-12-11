import uuid
from datetime import date, datetime
from enum import StrEnum
from types import MappingProxyType

from sqlalchemy import Date, DateTime, Enum, Index, String, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from documind.db.base import Base, TimestampMixin

TITLE_MAX_LENGTH = 500


class DocumentType(StrEnum):
    LAW = "law"
    DECREE = "decree"
    CIRCULAR = "circular"
    CONTRACT = "contract"
    OTHER = "other"


class SourceFormat(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    XLSX = "xlsx"


class DocumentStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    DONE = "done"
    FAILED = "failed"


def _enum_values(enum_cls: type[StrEnum]) -> list[str]:
    return [member.value for member in enum_cls]


class Document(TimestampMixin, Base):
    __tablename__ = "documents"
    __mapper_args__ = MappingProxyType({"eager_defaults": True})

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid, primary_key=True, default=uuid.uuid4, server_default=func.gen_random_uuid()
    )
    title: Mapped[str] = mapped_column(String(TITLE_MAX_LENGTH))
    doc_type: Mapped[DocumentType] = mapped_column(
        Enum(DocumentType, name="document_type", values_callable=_enum_values)
    )
    source_format: Mapped[SourceFormat | None] = mapped_column(
        Enum(SourceFormat, name="source_format", values_callable=_enum_values)
    )
    issued_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[DocumentStatus] = mapped_column(
        Enum(DocumentStatus, name="document_status", values_callable=_enum_values),
        default=DocumentStatus.PENDING,
        server_default=DocumentStatus.PENDING.value,
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


Index("ix_documents_created_at_id", Document.created_at.desc(), Document.id.desc())
