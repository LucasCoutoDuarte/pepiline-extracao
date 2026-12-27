from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

from app.schemas.documents import DocumentType

DocumentStatus = Literal["valid", "has_warnings", "has_errors"]
Severity = Literal["error", "warning"]


class InconsistencyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    field: str
    severity: Severity
    code: str
    message: str


class DocumentItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    kind: Literal["invoice_item", "parameter"]
    description: str
    quantity: float | None
    unit_price: float | None
    total_price: float | None
    measured_value: str | None
    unit: str | None
    reference_limit: str | None
    status: str | None


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    doc_type: DocumentType
    file_name: str
    mime_type: str
    file_size: int
    sha256: str
    status: DocumentStatus
    llm_model: str
    latency_ms: int
    created_at: datetime
    inconsistencies: list[InconsistencyOut]


class DocumentDetail(DocumentSummary):
    raw_json: dict[str, Any]
    items: list[DocumentItemOut]


class DocumentPage(BaseModel):
    items: list[DocumentSummary]
    total: int
    page: int
    page_size: int


class LLMHealth(BaseModel):
    configured: bool
    model: str | None


class HealthOut(BaseModel):
    status: Literal["ok", "unavailable"]
    database: Literal["ok", "unavailable"]
    llm: LLMHealth
