from datetime import date

import pytest

from app.schemas.documents import Contract, Invoice, ReportParameter, TechnicalReport
from app.services.validator import (
    Issue,
    is_out_of_limit,
    is_valid_tax_id,
    status_from,
    validate_document,
)
from tests import factories

TODAY = date(2026, 6, 1)


def issues_for(schema, data):
    issues = validate_document(schema.model_validate(data), today=TODAY)
    return [(i.field, i.severity, i.code) for i in issues]


def invoice_issues(**overrides):
    return issues_for(Invoice, factories.invoice(**overrides))


def contract_issues(**overrides):
    return issues_for(Contract, factories.contract(**overrides))


def report_issues(**overrides):
    return issues_for(TechnicalReport, factories.report(**overrides))


def item(quantity, unit_price, total_price):
    return {
        "description": "Item",
        "quantity": quantity,
        "unit_price": unit_price,
        "total_price": total_price,
    }


# --- Nota fiscal


def test_valid_invoice_has_no_issues():
    assert invoice_issues() == []


def test_item_total_mismatch_points_to_the_item():
    items = [item(2, 10, 20), item(3, 10, 31)]
    assert invoice_issues(items=items, taxes=0, total_amount=51) == [
        ("items[1].total_price", "error", "ITEM_TOTAL_MISMATCH")
    ]


def test_total_amount_mismatch():
    assert invoice_issues(total_amount=7639.0) == [
        ("total_amount", "error", "TOTAL_AMOUNT_MISMATCH")
    ]


def test_message_uses_brazilian_number_format():
    [issue] = validate_document(Invoice(**factories.invoice(total_amount=7639)), today=TODAY)
    assert "7.539,00" in issue.message and "7.639,00" in issue.message


@pytest.mark.parametrize(("total", "ok"), [(10.02, True), (9.98, True), (10.03, False)])
def test_tolerance_is_two_cents_inclusive(total, ok):
    assert (invoice_issues(items=[item(1, 10, 10)], taxes=0, total_amount=total) == []) is ok
    # O mesmo limite vale para o total de cada item.
    assert (invoice_issues(items=[item(1, 10, total)], taxes=0, total_amount=total) == []) is ok


def test_float_noise_is_not_a_mismatch():
    items = [item(3, 0.1, 0.3), item(1, 0.2, 0.2)]
    assert invoice_issues(items=items, taxes=None, total_amount=0.5) == []


def test_future_issue_date():
    assert invoice_issues(issue_date="2026-06-02") == [("issue_date", "error", "FUTURE_ISSUE_DATE")]
    assert invoice_issues(issue_date="2026-06-01") == []


@pytest.mark.parametrize("field", ["issuer_tax_id", "recipient_tax_id"])
def test_invalid_tax_id(field):
    assert invoice_issues(**{field: "11.222.333/0001-82"}) == [
        (field, "warning", "INVALID_TAX_ID")
    ]
    assert invoice_issues(**{field: None}) == []


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ("529.982.247-25", True),
        ("52998224725", True),
        ("11.222.333/0001-81", True),
        ("11222333000181", True),
        ("12.ABC.345/01DE-35", True),  # exemplo oficial de CNPJ alfanumérico
        ("12.ABC.345/01DE-36", False),
        ("529.982.247-24", False),
        ("111.111.111-11", False),
        ("00.000.000/0000-00", False),
        ("529.982.24725", False),
        ("123", False),
        ("isento", False),
    ],
)
def test_tax_id_format_and_check_digits(value, valid):
    assert is_valid_tax_id(value) is valid


# --- Contrato


def test_valid_contract_has_no_issues():
    assert contract_issues() == []


def test_end_date_before_start_date():
    assert contract_issues(start_date="2026-03-01", end_date="2026-02-28") == [
        ("end_date", "error", "END_DATE_BEFORE_START_DATE")
    ]
    assert contract_issues(start_date="2026-03-01", end_date="2026-03-01") == []
    assert contract_issues(end_date=None) == []


@pytest.mark.parametrize("value", [0, -1])
def test_non_positive_total_value(value):
    assert contract_issues(total_value=value) == [
        ("total_value", "error", "NON_POSITIVE_TOTAL_VALUE")
    ]


def test_fewer_than_two_identified_parties():
    party = {"name": "Vértice", "tax_id": None, "role": None}
    expected = [("parties", "error", "INSUFFICIENT_PARTIES")]
    assert contract_issues(parties=[party]) == expected
    assert contract_issues(parties=[party, {**party, "name": "  "}]) == expected
    assert contract_issues(parties=[party, party]) == []


# --- Laudo


def test_valid_report_has_no_issues():
    assert report_issues() == []


@pytest.mark.parametrize("field", ["report_code", "responsible_name", "conclusion"])
@pytest.mark.parametrize("empty", [None, "", "   "])
def test_missing_required_report_field(field, empty):
    assert report_issues(**{field: empty}) == [(field, "error", "MISSING_REQUIRED_FIELD")]


def test_out_of_limit_parameter_must_be_mentioned():
    parameters = [factories.parameter(), factories.parameter(measured_value="7,5")]
    assert report_issues(parameters=parameters, conclusion="Amostra aprovada.") == [
        ("parameters[1]", "warning", "OUT_OF_LIMIT_NOT_MENTIONED")
    ]
    assert report_issues(parameters=parameters, conclusion="A TURBIDEZ excede o limite.") == []


@pytest.mark.parametrize(
    ("name", "conclusion", "mentioned"),
    [
        ("Potencial hidrogeniônico (pH)", "O pH está elevado.", True),
        ("Resistência de isolamento", "A resistencia do isolamento é baixa.", True),
        ("pH", "O fosfato e o graphite estão normais.", False),
        ("Resistência de isolamento", "A resistência mecânica é boa.", False),
    ],
)
def test_mention_matches_whole_words_and_acronyms(name, conclusion, mentioned):
    parameters = [factories.parameter(name=name, measured_value="99")]
    assert (report_issues(parameters=parameters, conclusion=conclusion) == []) is mentioned


@pytest.mark.parametrize(
    ("measured", "limit", "out"),
    [
        ("5,0", "máx. 5,0", False),
        ("5,1", "máximo 5,0", True),
        ("5.1", "<= 5", True),
        ("5", "< 5", True),
        ("5", "≤ 5", False),
        ("11", "até 10 mg/L", True),
        ("4", "mín. 5", True),
        ("5", ">= 5", False),
        ("5", "> 5", True),
        ("12", "mín. 5 / máx. 10", True),
        ("7", "mín. 5 / máx. 10", False),
        ("9,1", "6,0 a 9,0", True),
        ("9,1 mg/L", "6,0-9,0", True),
        ("7", "entre 6 e 9", False),
        ("-3", "-5 a 10", False),
        ("226", "220 ± 5", True),
        ("224", "220 ± 5", False),
        ("1.200,5", "máx. 1.500,0", False),
    ],
)
def test_limit_is_compared_deterministically(measured, limit, out):
    """O status do LLM é o oposto do esperado, então só a comparação numérica acerta."""
    status = "within_limit" if out else "out_of_limit"
    assert (
        is_out_of_limit(
            ReportParameter(
                **factories.parameter(measured_value=measured, reference_limit=limit, status=status)
            )
        )
        is out
    )


@pytest.mark.parametrize(
    ("measured", "limit"),
    [
        ("Presente", "Ausente"),
        ("< 0,5", "máx. 5"),
        ("10 a 12", "máx. 5"),
        ("7", None),
        ("7", "conforme NBR"),
        ("1.500", "máx. 2"),
        ("1,5 x 10³", "máx. 2"),
        ("7", "máx. 10 x 10³"),
    ],
)
@pytest.mark.parametrize(("status", "out"), [("within_limit", False), ("out_of_limit", True)])
def test_status_is_used_when_limit_is_not_comparable(measured, limit, status, out):
    parameter = factories.parameter(measured_value=measured, reference_limit=limit, status=status)
    assert is_out_of_limit(ReportParameter(**parameter)) is out


# --- Status


def test_status_follows_the_worst_severity():
    error, warning = Issue("f", "error", "C", "m"), Issue("f", "warning", "C", "m")
    assert status_from([]) == "valid"
    assert status_from([warning]) == "has_warnings"
    assert status_from([warning, error]) == "has_errors"
