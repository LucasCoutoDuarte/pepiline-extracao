import pytest
from pydantic import ValidationError

from app.schemas.documents import SCHEMAS, DocumentClassification
from tests import factories

VALID = {
    "invoice": factories.invoice,
    "contract": factories.contract,
    "technical_report": factories.report,
}


@pytest.mark.parametrize("doc_type", SCHEMAS)
def test_accepts_valid_document(doc_type):
    data = VALID[doc_type]()
    assert SCHEMAS[doc_type].model_validate(data).model_dump(mode="json") == data


@pytest.mark.parametrize("doc_type", SCHEMAS)
def test_rejects_extra_field(doc_type):
    with pytest.raises(ValidationError, match="extra_forbidden"):
        SCHEMAS[doc_type].model_validate(VALID[doc_type](unexpected=1))


@pytest.mark.parametrize(
    ("doc_type", "field"),
    [("invoice", "items"), ("contract", "parties"), ("technical_report", "parameters")],
)
def test_rejects_extra_field_in_nested_object(doc_type, field):
    data = VALID[doc_type]()
    data[field][0]["unexpected"] = 1
    with pytest.raises(ValidationError, match="extra_forbidden"):
        SCHEMAS[doc_type].model_validate(data)


@pytest.mark.parametrize("doc_type", SCHEMAS)
def test_every_field_is_required(doc_type):
    for field in SCHEMAS[doc_type].model_fields:
        data = VALID[doc_type]()
        del data[field]
        with pytest.raises(ValidationError, match="missing"):
            SCHEMAS[doc_type].model_validate(data)


@pytest.mark.parametrize(
    ("doc_type", "overrides"),
    [
        ("invoice", {"issue_date": "12/03/2026"}),
        ("invoice", {"total_amount": "mil reais"}),
        ("invoice", {"total_amount": float("nan")}),
        ("contract", {"obligations": "texto solto"}),
        ("technical_report", {"parameters": [factories.parameter(status="ok")]}),
    ],
)
def test_rejects_wrong_types(doc_type, overrides):
    with pytest.raises(ValidationError):
        SCHEMAS[doc_type].model_validate(VALID[doc_type](**overrides))


def test_rejects_unknown_document_type():
    with pytest.raises(ValidationError):
        DocumentClassification(doc_type="passport")


@pytest.mark.parametrize("schema", [*SCHEMAS.values(), DocumentClassification])
def test_json_schema_meets_structured_outputs_strict_mode(schema):
    """O modo strict exige additionalProperties=false e todas as propriedades em required."""
    root = schema.model_json_schema()
    for node in [root, *root.get("$defs", {}).values()]:
        if node.get("type") == "object":
            assert node["additionalProperties"] is False
            assert set(node["required"]) == set(node["properties"])
