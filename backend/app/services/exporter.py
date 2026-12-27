"""Exportação dos documentos filtrados em CSV e JSON."""

import csv
import io
import json
from collections.abc import Sequence

from app.models import Document
from app.schemas.api import DocumentDetail

CSV_COLUMNS = [
    "id",
    "file_name",
    "doc_type",
    "status",
    "llm_model",
    "latency_ms",
    "created_at",
    "error_count",
    "warning_count",
    "inconsistencies",
    "structured_data",
]


def to_csv(documents: Sequence[Document]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(CSV_COLUMNS)
    for document in documents:
        issues = document.inconsistencies
        writer.writerow(
            [
                document.id,
                _safe_cell(document.file_name),
                document.doc_type,
                document.status,
                _safe_cell(document.llm_model),
                document.latency_ms,
                document.created_at.isoformat(),
                sum(issue.severity == "error" for issue in issues),
                sum(issue.severity == "warning" for issue in issues),
                " | ".join(f"{issue.code}: {issue.message}" for issue in issues),
                json.dumps(document.raw_json, ensure_ascii=False),
            ]
        )
    return "\ufeff" + buffer.getvalue()  # BOM: o Excel reconhece os acentos


def to_json(documents: Sequence[Document]) -> str:
    details = [DocumentDetail.model_validate(d).model_dump(mode="json") for d in documents]
    return json.dumps(details, ensure_ascii=False, indent=2)


def _safe_cell(value: str) -> str:
    """Impede que uma planilha interprete o texto como fórmula (CSV injection)."""
    return f"'{value}" if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value
