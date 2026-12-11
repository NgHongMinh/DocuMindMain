from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "57851a819508"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

document_type = postgresql.ENUM(
    "law", "decree", "circular", "contract", "other", name="document_type", create_type=False
)
source_format = postgresql.ENUM("pdf", "docx", "xlsx", name="source_format", create_type=False)
document_status = postgresql.ENUM(
    "pending", "processing", "done", "failed", name="document_status", create_type=False
)
ENUM_TYPES = (document_type, source_format, document_status)


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in ENUM_TYPES:
        enum_type.create(bind)

    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column("doc_type", document_type, nullable=False),
        sa.Column("source_format", source_format, nullable=True),
        sa.Column("issued_date", sa.Date(), nullable=True),
        sa.Column("status", document_status, server_default="pending", nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
    )
    op.create_index(
        "ix_documents_created_at_id",
        "documents",
        [sa.literal_column("created_at DESC"), sa.literal_column("id DESC")],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_documents_created_at_id", table_name="documents")
    op.drop_table("documents")
    bind = op.get_bind()
    for enum_type in reversed(ENUM_TYPES):
        enum_type.drop(bind)
