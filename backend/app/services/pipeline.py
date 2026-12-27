"""Orquestra extração, validação e persistência de um documento."""

import hashlib
import time
from collections.abc import Callable

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import DuplicateDocumentError
from app.models import Document, DocumentItem, Inconsistency
from app.schemas.documents import (
    SCHEMAS,
    DocumentData,
    DocumentType,
    Invoice,
    TechnicalReport,
)
from app.services.extractor import extract_content, validate_file
from app.services.llm_parser import LLMParser
from app.services.samples import SAMPLES, render_pdf
from app.services.validator import normalize_text, status_from, validate_document

MOCK_MODEL = "mock"

ParseFunction = Callable[[], tuple[DocumentType, DocumentData]]


def process_upload(
    db: Session,
    settings: Settings,
    *,
    file_name: str,
    content_type: str | None,
    data: bytes,
    doc_type: DocumentType | None,
) -> Document:
    mime = validate_file(file_name, content_type, data, settings.max_upload_mb)
    if existing := _find_by_hash(db, data):
        raise _duplicate(existing)
    content = extract_content(data, mime, settings.max_scanned_pages)
    parser = LLMParser(settings)
    return _parse_and_save(
        db, file_name, mime, data, parser.model, lambda: parser.parse(content, doc_type)
    )


def load_samples(db: Session, settings: Settings) -> list[Document]:
    """Processa os exemplos com o LLM ou, sem LLM configurado, com os dados de referência."""
    documents = []
    for sample in SAMPLES:
        data = render_pdf(sample)
        document = _find_by_hash(db, data)
        if document is None and settings.llm_configured:
            document = process_upload(
                db,
                settings,
                file_name=sample.file_name,
                content_type="application/pdf",
                data=data,
                doc_type=sample.doc_type,
            )
        elif document is None:
            parsed = SCHEMAS[sample.doc_type].model_validate(sample.data)
            document = _parse_and_save(
                db,
                sample.file_name,
                "application/pdf",
                data,
                MOCK_MODEL,
                lambda result=(sample.doc_type, parsed): result,
            )
        documents.append(document)
    return documents


def _parse_and_save(
    db: Session, file_name: str, mime: str, data: bytes, model: str, parse: ParseFunction
) -> Document:
    db.rollback()  # devolve a conexão ao pool durante a chamada ao LLM, que pode ser longa
    started = time.perf_counter()
    doc_type, parsed = parse()
    latency_ms = round((time.perf_counter() - started) * 1000)

    issues = validate_document(parsed)
    raw_json = parsed.model_dump(mode="json")
    document = Document(
        doc_type=doc_type,
        file_name=file_name,
        mime_type=mime,
        file_size=len(data),
        sha256=_sha256(data),
        status=status_from(issues),
        raw_json=raw_json,
        search_text=normalize_text("\n".join([file_name, *_strings(raw_json)])),
        llm_model=model,
        latency_ms=latency_ms,
        items=_build_items(parsed),
        inconsistencies=[
            Inconsistency(
                field=issue.field,
                severity=issue.severity,
                code=issue.code,
                message=issue.message,
            )
            for issue in issues
        ],
    )
    db.add(document)
    try:
        db.commit()
    except IntegrityError:
        # Outro upload do mesmo arquivo terminou enquanto este era processado.
        db.rollback()
        if existing := _find_by_hash(db, data):
            raise _duplicate(existing) from None
        raise
    return document


def _build_items(parsed: DocumentData) -> list[DocumentItem]:
    match parsed:
        case Invoice():
            return [
                DocumentItem(position=position, kind="invoice_item", **item.model_dump())
                for position, item in enumerate(parsed.items, start=1)
            ]
        case TechnicalReport():
            return [
                DocumentItem(
                    position=position,
                    kind="parameter",
                    description=parameter.name,
                    **parameter.model_dump(exclude={"name"}),
                )
                for position, parameter in enumerate(parsed.parameters, start=1)
            ]
        case _:
            return []


def _strings(value: object) -> list[str]:
    """Todos os textos de um JSON, em profundidade, sem as chaves."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        value = list(value.values())
    if isinstance(value, list):
        return [text for child in value for text in _strings(child)]
    return []


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _find_by_hash(db: Session, data: bytes) -> Document | None:
    return db.scalar(select(Document).where(Document.sha256 == _sha256(data)))


def _duplicate(existing: Document) -> DuplicateDocumentError:
    return DuplicateDocumentError(
        f"Este arquivo já foi processado como documento #{existing.id}.", document_id=existing.id
    )
