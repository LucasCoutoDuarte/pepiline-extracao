import csv
import io
import json
import re
from datetime import UTC, datetime

import httpx
import openai
import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.core.database import get_db
from app.main import app
from app.models import Document, DocumentItem, Inconsistency
from tests import factories

API = "/api/v1/documents"


def upload(client, data=None, name="nota.pdf", mime="application/pdf", **form):
    files = {"file": (name, factories.text_pdf() if data is None else data, mime)}
    return client.post(f"{API}/extract", files=files, data=form)


@pytest.fixture
def samples(client):
    response = client.post(f"{API}/load-samples")
    assert response.status_code == 200
    return {document["doc_type"]: document for document in response.json()}


def names(response):
    assert response.status_code == 200, response.text
    return {document["file_name"] for document in response.json()["items"]}


INVOICE = "nota_fiscal_erro_soma.pdf"
CONTRACT = "contrato_data_inconsistente.pdf"
REPORT = "laudo_tecnico_valido.pdf"

# --- load-samples


def test_load_samples_offline_detects_the_planted_errors(samples):
    found = {
        doc_type: (document["status"], [i["code"] for i in document["inconsistencies"]])
        for doc_type, document in samples.items()
    }
    assert found == {
        "invoice": ("has_errors", ["TOTAL_AMOUNT_MISMATCH"]),
        "contract": ("has_errors", ["END_DATE_BEFORE_START_DATE"]),
        "technical_report": ("valid", []),
    }
    assert {document["llm_model"] for document in samples.values()} == {"mock"}


def test_load_samples_is_idempotent(client, samples):
    again = client.post(f"{API}/load-samples").json()
    assert {d["id"] for d in again} == {d["id"] for d in samples.values()}
    assert client.get(API).json()["total"] == 3


def test_load_samples_uses_the_llm_when_configured(client, with_llm, llm):
    llm.queue(factories.invoice(), factories.contract(), factories.report())
    documents = client.post(f"{API}/load-samples").json()
    assert {d["llm_model"] for d in documents} == {"fake-model"}
    assert "7.639,00" in llm.calls[0]["messages"][1]["content"]


# --- extract


def test_extract_persists_document_items_and_inconsistencies(client, db, with_llm, llm):
    llm.queue({"doc_type": "invoice"}, factories.invoice(total_amount=1.0))
    response = upload(client)
    assert response.status_code == 201
    body = response.json()
    assert body["doc_type"] == "invoice"
    assert body["status"] == "has_errors"
    assert body["llm_model"] == "fake-model"
    assert len(body["sha256"]) == 64
    assert body["raw_json"]["total_amount"] == 1.0
    assert body["items"][1]["description"] == "Válvula de esfera 1 pol."
    assert body["items"][1]["unit_price"] == 89.9
    assert db.scalar(select(func.count(DocumentItem.id))) == 3
    assert db.scalar(select(func.count(Inconsistency.id))) == 1


def test_extract_with_manual_type_normalizes_parameters(client, with_llm, llm):
    llm.queue(factories.report())
    body = upload(client, doc_type="technical_report").json()
    assert len(llm.calls) == 1
    assert body["items"][0]["kind"] == "parameter"
    assert body["items"][0]["measured_value"] == "7,2"


def test_extract_image(client, with_llm, llm):
    llm.queue(factories.invoice())
    response = upload(client, factories.png(), "foto.png", "image/png", doc_type="invoice")
    assert response.status_code == 201
    assert response.json()["mime_type"] == "image/png"


def test_duplicate_upload_is_rejected_without_calling_the_llm(client, with_llm, llm):
    llm.queue(factories.invoice())
    data = factories.text_pdf()
    first = upload(client, data, doc_type="invoice").json()
    second = upload(client, data, name="outro.pdf", doc_type="invoice")
    assert second.status_code == 409
    assert second.json()["document_id"] == first["id"]
    assert len(llm.calls) == 1


@pytest.mark.parametrize(
    ("kwargs", "status", "code"),
    [
        ({"name": "nota.txt"}, 415, "UNSUPPORTED_FILE"),
        ({"mime": "image/png"}, 415, "UNSUPPORTED_FILE"),
        ({"data": b"%PDF-" + b"0" * 1024 * 1024}, 413, "FILE_TOO_LARGE"),
        ({"data": b"%PDF-lixo"}, 422, "UNREADABLE_FILE"),
    ],
)
def test_extract_rejects_invalid_files(client, with_llm, kwargs, status, code):
    response = upload(client, **kwargs)
    assert (response.status_code, response.json()["code"]) == (status, code)


def test_extract_rejects_unknown_type(client, with_llm):
    assert upload(client, doc_type="passport").status_code == 422


def test_extract_without_llm_returns_503(client):
    response = upload(client)
    assert (response.status_code, response.json()["code"]) == (503, "LLM_UNAVAILABLE")


def test_provider_outage_returns_503_and_api_keeps_working(client, with_llm, llm):
    request = httpx.Request("POST", "http://llm.test")
    llm.queue(openai.APIConnectionError(request=request))
    response = upload(client)
    assert (response.status_code, response.json()["code"]) == (503, "LLM_UNAVAILABLE")
    assert client.get(API).json()["total"] == 0


def test_persistently_invalid_llm_answer_returns_502(client, with_llm, llm):
    llm.queue("{}", "{}", "{}")
    response = upload(client, doc_type="invoice")
    assert (response.status_code, response.json()["code"]) == (502, "LLM_INVALID_RESPONSE")


# --- CRUD


def test_get_returns_full_detail(client, samples):
    invoice = samples["invoice"]
    assert client.get(f"{API}/{invoice['id']}").json() == invoice
    assert len(invoice["items"]) == 3
    assert invoice["raw_json"]["issuer_name"] == "Aurora Suprimentos Industriais Ltda."


def test_delete_removes_children(client, db, samples):
    url = f"{API}/{samples['invoice']['id']}"
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert client.delete(url).status_code == 404
    kinds = db.scalars(select(DocumentItem.kind).distinct()).all()
    assert kinds == ["parameter"]
    assert db.scalar(select(func.count(Inconsistency.id))) == 1


def test_unknown_and_invalid_ids(client):
    assert client.get(f"{API}/999").status_code == 404
    assert client.get(f"{API}/0").status_code == 422
    assert client.get(f"{API}/{2**40}").status_code == 422


# --- Filtros


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({}, {INVOICE, CONTRACT, REPORT}),
        ({"doc_type": "contract"}, {CONTRACT}),
        ({"status": "valid"}, {REPORT}),
        ({"status": "has_errors"}, {INVOICE, CONTRACT}),
        ({"status": "has_errors", "doc_type": "invoice"}, {INVOICE}),
        ({"q": "AURORA"}, {INVOICE}),
        ({"q": "manutencao"}, {CONTRACT}),
        ({"q": "Manutenção"}, {CONTRACT}),
        ({"q": "vértice"}, {CONTRACT}),
        ({"q": "laudo_tecnico"}, {REPORT}),
        ({"q": "total_amount"}, set()),  # nomes de campos do JSON não contam
        ({"q": "%"}, set()),  # curingas do LIKE são literais
        ({"q": "\x00"}, {INVOICE, CONTRACT, REPORT}),
    ],
)
def test_filters(client, samples, params, expected):
    assert names(client.get(API, params=params)) == expected


def test_date_filters_are_inclusive(client, db, samples):
    for doc_type, moment in [
        ("invoice", datetime(2026, 1, 10, 0, 0, tzinfo=UTC)),
        ("contract", datetime(2026, 1, 20, 23, 59, 59, tzinfo=UTC)),
        ("technical_report", datetime(2026, 1, 21, 0, 0, tzinfo=UTC)),
    ]:
        db.get(Document, samples[doc_type]["id"]).created_at = moment
    db.commit()
    params = {"date_from": "2026-01-10", "date_to": "2026-01-20"}
    assert names(client.get(API, params=params)) == {INVOICE, CONTRACT}
    assert names(client.get(API, params={"date_from": "2026-01-21"})) == {REPORT}
    assert names(client.get(API, params={"date_to": "2026-01-10"})) == {INVOICE}
    assert names(client.get(API, params={"date_to": "9999-12-31"})) == {INVOICE, CONTRACT, REPORT}


@pytest.mark.parametrize("params", [{"doc_type": "x"}, {"status": "x"}, {"date_from": "x"}])
def test_invalid_filters_are_rejected(client, params):
    assert client.get(API, params=params).status_code == 422


def test_pagination(client, samples):
    first = client.get(API, params={"page": 1, "page_size": 2}).json()
    second = client.get(API, params={"page": 2, "page_size": 2}).json()
    assert (first["total"], first["page"], first["page_size"]) == (3, 1, 2)
    ids = [d["id"] for d in first["items"] + second["items"]]
    assert ids == sorted(ids, reverse=True)
    assert len(set(ids)) == 3


# --- Exportação


def export(client, **params):
    response = client.get(f"{API}/export", params=params)
    assert response.status_code == 200
    assert f"structdoc.{params['format']}" in response.headers["content-disposition"]
    return response


def read_csv(text):
    return list(csv.DictReader(io.StringIO(text), delimiter=";"))


def test_export_csv(client, samples):
    text = export(client, format="csv").content.decode("utf-8-sig")
    rows = {row["file_name"]: row for row in read_csv(text)}
    assert set(rows) == {INVOICE, CONTRACT, REPORT}
    assert rows[INVOICE]["error_count"] == "1"
    assert rows[INVOICE]["inconsistencies"].startswith("TOTAL_AMOUNT_MISMATCH: ")
    assert json.loads(rows[CONTRACT]["structured_data"]) == samples["contract"]["raw_json"]


def test_export_json(client, samples):
    documents = export(client, format="json").json()
    assert {d["doc_type"]: d for d in documents} == samples


def test_export_respects_filters(client, samples):
    filters = {"doc_type": "invoice", "status": "has_errors", "q": "aurora"}
    assert [d["file_name"] for d in export(client, format="json", **filters).json()] == [INVOICE]
    text = export(client, format="csv", **filters).content.decode("utf-8-sig")
    assert len(read_csv(text)) == 1


def test_export_csv_neutralizes_formulas(client, with_llm, llm):
    llm.queue(factories.invoice())
    upload(client, name="=HYPERLINK(1).pdf", doc_type="invoice")
    text = export(client, format="csv").content.decode("utf-8-sig")
    assert read_csv(text)[0]["file_name"] == "'=HYPERLINK(1).pdf"


@pytest.mark.parametrize("separator", [";", ",", "\t", "\n"])
@pytest.mark.parametrize("formula", ["=1+1", "+1", "-1", "@A1", ' "=1+1'])
def test_export_csv_neutralizes_formulas_inside_text(client, with_llm, llm, separator, formula):
    payload = f"x{separator}{formula}{separator}y"
    llm.queue(factories.invoice(issuer_tax_id=payload, issuer_name=payload))
    upload(client, name=f"nota{separator}{formula}{separator}.pdf", doc_type="invoice")
    text = export(client, format="csv").content.decode("utf-8-sig")
    # Uma planilha pode separar por qualquer um destes caracteres e tratar as aspas como texto.
    for cell in re.split(r"[;,\t\r\n]", text):
        assert not cell.lstrip(' "').startswith(("=", "+", "-", "@")), cell
    [row] = read_csv(text)
    assert "INVALID_TAX_ID" in row["inconsistencies"]
    assert json.loads(row["structured_data"])["issuer_tax_id"] == payload


def test_export_requires_known_format(client):
    assert client.get(f"{API}/export").status_code == 422
    assert client.get(f"{API}/export", params={"format": "xml"}).status_code == 422


# --- Health


def test_health(client, with_llm):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": "ok",
        "llm": {"configured": True, "model": "fake-model"},
    }


def test_database_outage_returns_503(client):
    class BrokenSession:
        def execute(self, *_):
            raise OperationalError("SELECT 1", {}, Exception("sem conexão"))

        scalars = execute

    app.dependency_overrides[get_db] = BrokenSession
    health = client.get("/api/v1/health")
    assert (health.status_code, health.json()["database"]) == (503, "unavailable")
    listing = client.get(API)
    assert (listing.status_code, listing.json()["code"]) == (503, "DATABASE_UNAVAILABLE")
