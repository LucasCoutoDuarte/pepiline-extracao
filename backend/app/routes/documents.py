from datetime import UTC, date, datetime, time
from pathlib import PurePath
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Header, Path, Query, Response, UploadFile
from pydantic import SecretStr
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import DocumentNotFoundError
from app.core.llm_providers import ProviderId
from app.models import Document
from app.schemas.api import DocumentDetail, DocumentPage, DocumentStatus
from app.schemas.documents import DocumentType
from app.services import exporter, pipeline
from app.services.validator import normalize_text

router = APIRouter(prefix="/documents", tags=["documents"])

DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
LLMApiKey = Annotated[
    SecretStr | None,
    Header(alias="X-LLM-API-Key", description="Usada só nesta requisição; não é armazenada"),
]
DocumentId = Annotated[int, Path(ge=1, le=2**31 - 1)]


def filtered_documents(
    doc_type: DocumentType | None = None,
    status: DocumentStatus | None = None,
    date_from: Annotated[date | None, Query(description="Processado a partir de (UTC)")] = None,
    date_to: Annotated[date | None, Query(description="Processado até, inclusive (UTC)")] = None,
    q: Annotated[str | None, Query(max_length=200, description="Busca textual")] = None,
) -> Select[tuple[Document]]:
    query = select(Document)
    if doc_type:
        query = query.where(Document.doc_type == doc_type)
    if status:
        query = query.where(Document.status == status)
    if date_from:
        query = query.where(Document.created_at >= datetime.combine(date_from, time.min, UTC))
    if date_to:
        query = query.where(Document.created_at <= datetime.combine(date_to, time.max, UTC))
    if q and (term := normalize_text(q.replace("\x00", "")).strip()):
        query = query.where(Document.search_text.contains(term, autoescape=True))
    return query


FilteredDocuments = Annotated[Select[tuple[Document]], Depends(filtered_documents)]
NEWEST_FIRST = (Document.created_at.desc(), Document.id.desc())


@router.post("/extract", response_model=DocumentDetail, status_code=201)
def extract_document(
    db: DbSession,
    settings: AppSettings,
    file: Annotated[UploadFile, File()],
    doc_type: Annotated[Literal["auto"] | DocumentType, Form()] = "auto",
    provider: Annotated[ProviderId | None, Form()] = None,
    base_url: Annotated[str | None, Form(max_length=500)] = None,
    model: Annotated[str | None, Form(max_length=200)] = None,
    api_key: LLMApiKey = None,
) -> Document:
    settings = settings.with_llm_override(provider, base_url, model, api_key)
    # Um byte além do limite basta para detectar o excesso sem carregar o arquivo inteiro.
    data = file.file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    return pipeline.process_upload(
        db,
        settings,
        file_name=PurePath(file.filename or "").name.replace("\x00", ""),
        content_type=file.content_type,
        data=data,
        doc_type=None if doc_type == "auto" else doc_type,
    )


@router.post("/load-samples", response_model=list[DocumentDetail])
def load_samples(db: DbSession, settings: AppSettings) -> list[Document]:
    return pipeline.load_samples(db, settings)


@router.get("", response_model=DocumentPage)
def list_documents(
    db: DbSession,
    query: FilteredDocuments,
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> dict[str, object]:
    documents = db.scalars(
        query.options(selectinload(Document.inconsistencies))
        .order_by(*NEWEST_FIRST)
        .limit(page_size)
        .offset((page - 1) * page_size)
    ).all()
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    return {"items": documents, "total": total, "page": page, "page_size": page_size}


@router.get("/export")
def export_documents(
    db: DbSession,
    query: FilteredDocuments,
    format: Annotated[Literal["csv", "json"], Query()],
) -> Response:
    documents = db.scalars(
        query.options(
            selectinload(Document.inconsistencies), selectinload(Document.items)
        ).order_by(*NEWEST_FIRST)
    ).all()
    if format == "csv":
        content, media_type = exporter.to_csv(documents), "text/csv; charset=utf-8"
    else:
        content, media_type = exporter.to_json(documents), "application/json"
    return Response(
        content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="structdoc.{format}"'},
    )


@router.get("/{document_id}", response_model=DocumentDetail)
def get_document(db: DbSession, document_id: DocumentId) -> Document:
    return _get_or_404(db, document_id)


@router.delete("/{document_id}", status_code=204)
def delete_document(db: DbSession, document_id: DocumentId) -> None:
    db.delete(_get_or_404(db, document_id))
    db.commit()


def _get_or_404(db: Session, document_id: int) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise DocumentNotFoundError(f"Documento {document_id} não encontrado.")
    return document
