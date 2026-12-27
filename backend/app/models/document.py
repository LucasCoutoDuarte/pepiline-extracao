from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    TypeDecorator,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UTCDateTime(TypeDecorator[datetime]):
    """Devolve sempre UTC; o PostgreSQL usaria o fuso da conexão."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_result_value(self, value: datetime | None, dialect: object) -> datetime | None:
        if value is None:
            return None
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(
            "doc_type IN ('invoice', 'contract', 'technical_report')", name="ck_documents_doc_type"
        ),
        CheckConstraint(
            "status IN ('valid', 'has_warnings', 'has_errors')", name="ck_documents_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    doc_type: Mapped[str] = mapped_column(String(32), index=True)
    file_name: Mapped[str] = mapped_column(Text)
    mime_type: Mapped[str] = mapped_column(String(64))
    file_size: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(16), index=True)
    raw_json: Mapped[dict[str, Any]] = mapped_column(JSON().with_variant(JSONB(), "postgresql"))
    # Valores textuais do documento, sem acentos e em minúsculas, para a busca `q`.
    search_text: Mapped[str] = mapped_column(Text)
    llm_model: Mapped[str] = mapped_column(Text)
    latency_ms: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=lambda: datetime.now(UTC), index=True
    )

    items: Mapped[list["DocumentItem"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="DocumentItem.position"
    )
    inconsistencies: Mapped[list["Inconsistency"]] = relationship(
        cascade="all, delete-orphan", passive_deletes=True, order_by="Inconsistency.id"
    )


class DocumentItem(Base):
    """Item de nota fiscal ou parâmetro medido de laudo técnico."""

    __tablename__ = "document_items"
    __table_args__ = (
        CheckConstraint("kind IN ('invoice_item', 'parameter')", name="ck_document_items_kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    kind: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text)
    quantity: Mapped[Decimal | None] = mapped_column(Numeric)
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric)
    total_price: Mapped[Decimal | None] = mapped_column(Numeric)
    measured_value: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str | None] = mapped_column(Text)
    reference_limit: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str | None] = mapped_column(String(16))


class Inconsistency(Base):
    __tablename__ = "inconsistencies"
    __table_args__ = (
        CheckConstraint("severity IN ('error', 'warning')", name="ck_inconsistencies_severity"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), index=True
    )
    field: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(8))
    code: Mapped[str] = mapped_column(String(64))
    message: Mapped[str] = mapped_column(Text)
