"""Motor determinístico de inconsistências: regras em Python puro, sem LLM."""

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.schemas.api import DocumentStatus, Severity
from app.schemas.documents import (
    Contract,
    DocumentData,
    Invoice,
    ReportParameter,
    TechnicalReport,
)

TOLERANCE = Decimal("0.02")


@dataclass(frozen=True)
class Issue:
    field: str
    severity: Severity
    code: str
    message: str


def validate_document(data: DocumentData, today: date | None = None) -> list[Issue]:
    match data:
        case Invoice():
            return _validate_invoice(data, today or date.today())
        case Contract():
            return _validate_contract(data)
        case TechnicalReport():
            return _validate_report(data)


def status_from(issues: list[Issue]) -> DocumentStatus:
    severities = {issue.severity for issue in issues}
    if "error" in severities:
        return "has_errors"
    return "has_warnings" if severities else "valid"


def normalize_text(value: str) -> str:
    """Minúsculas e sem acentos."""
    decomposed = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in decomposed if not unicodedata.combining(char))


# --- Nota fiscal ---------------------------------------------------------------------------


def _validate_invoice(invoice: Invoice, today: date) -> list[Issue]:
    issues: list[Issue] = []

    items_sum = Decimal(0)
    for index, item in enumerate(invoice.items):
        total = _decimal(item.total_price)
        expected = _decimal(item.quantity) * _decimal(item.unit_price)
        items_sum += total
        if abs(expected - total) > TOLERANCE:
            issues.append(
                Issue(
                    f"items[{index}].total_price",
                    "error",
                    "ITEM_TOTAL_MISMATCH",
                    f"Item {index + 1}: quantidade x preço unitário = {_format(expected)}, "
                    f"mas o total informado é {_format(total)}.",
                )
            )

    expected_total = items_sum + _decimal(invoice.taxes or 0)
    total_amount = _decimal(invoice.total_amount)
    if abs(expected_total - total_amount) > TOLERANCE:
        issues.append(
            Issue(
                "total_amount",
                "error",
                "TOTAL_AMOUNT_MISMATCH",
                f"Soma dos itens + impostos = {_format(expected_total)}, "
                f"mas o total informado é {_format(total_amount)}.",
            )
        )

    if invoice.issue_date and invoice.issue_date > today:
        issues.append(
            Issue(
                "issue_date",
                "error",
                "FUTURE_ISSUE_DATE",
                f"A data de emissão ({invoice.issue_date:%d/%m/%Y}) está no futuro.",
            )
        )

    for field, label in (("issuer_tax_id", "emitente"), ("recipient_tax_id", "destinatário")):
        tax_id = getattr(invoice, field)
        if tax_id and not is_valid_tax_id(tax_id):
            issues.append(
                Issue(
                    field,
                    "warning",
                    "INVALID_TAX_ID",
                    f"O CPF/CNPJ do {label} ({tax_id}) é inválido.",
                )
            )
    return issues


def _decimal(value: float) -> Decimal:
    return Decimal(str(value))


def _format(value: Decimal) -> str:
    """1234.5 -> 1.234,50"""
    return f"{value:,.2f}".translate(str.maketrans(",.", ".,"))


def is_valid_tax_id(value: str) -> bool:
    """Valida CPF ou CNPJ (inclusive o alfanumérico), com ou sem pontuação."""
    code = value.strip().upper()
    if re.fullmatch(r"\d{3}\.\d{3}\.\d{3}-\d{2}|\d{11}", code, re.ASCII):
        code = re.sub(r"\D", "", code)
        weights = [range(10, 1, -1), range(11, 1, -1)]
    elif re.fullmatch(
        r"[A-Z\d]{2}\.[A-Z\d]{3}\.[A-Z\d]{3}/[A-Z\d]{4}-\d{2}|[A-Z\d]{12}\d{2}", code, re.ASCII
    ):
        code = re.sub(r"[./-]", "", code)
        weights = [(5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2), (6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)]
    else:
        return False
    if len(set(code)) == 1:
        return False
    for weight in weights:
        # No CNPJ alfanumérico cada caractere vale seu código ASCII menos 48.
        remainder = sum((ord(c) - 48) * w for c, w in zip(code, weight, strict=False)) % 11
        if int(code[len(weight)]) != (0 if remainder < 2 else 11 - remainder):
            return False
    return True


# --- Contrato ------------------------------------------------------------------------------


def _validate_contract(contract: Contract) -> list[Issue]:
    issues: list[Issue] = []
    start, end = contract.start_date, contract.end_date
    if start and end and end < start:
        issues.append(
            Issue(
                "end_date",
                "error",
                "END_DATE_BEFORE_START_DATE",
                f"O término ({end:%d/%m/%Y}) é anterior ao início ({start:%d/%m/%Y}).",
            )
        )
    if contract.total_value is not None and contract.total_value <= 0:
        issues.append(
            Issue(
                "total_value",
                "error",
                "NON_POSITIVE_TOTAL_VALUE",
                f"O valor total ({_format(_decimal(contract.total_value))}) deve ser maior que zero.",
            )
        )
    identified = sum(1 for party in contract.parties if party.name)
    if identified < 2:
        issues.append(
            Issue(
                "parties",
                "error",
                "INSUFFICIENT_PARTIES",
                f"O contrato exige ao menos 2 partes identificadas; encontrada(s): {identified}.",
            )
        )
    return issues


# --- Laudo técnico -------------------------------------------------------------------------

REQUIRED_REPORT_FIELDS = {
    "report_code": "código do laudo",
    "responsible_name": "responsável técnico",
    "conclusion": "conclusão",
}


def _validate_report(report: TechnicalReport) -> list[Issue]:
    issues = [
        Issue(field, "error", "MISSING_REQUIRED_FIELD", f"Campo obrigatório vazio: {label}.")
        for field, label in REQUIRED_REPORT_FIELDS.items()
        if not getattr(report, field)
    ]
    for index, parameter in enumerate(report.parameters):
        if is_out_of_limit(parameter) and not _is_mentioned(
            parameter.name, report.conclusion or ""
        ):
            issues.append(
                Issue(
                    f"parameters[{index}]",
                    "warning",
                    "OUT_OF_LIMIT_NOT_MENTIONED",
                    f"{parameter.name} está fora do limite ({parameter.measured_value}; "
                    f"referência: {parameter.reference_limit or 'não informada'}) e não é "
                    "citado na conclusão.",
                )
            )
    return issues


# Quantificadores possessivos; notação científica ("1,5 x 10³", "1e3") não é interpretada.
NUMBER = r"[-+]?\d++(?:[.,]\d++)*+(?!\s*(?:[x×*]\s*10|e[-+]?\d))"
UPPER_BOUND = re.compile(rf"(?:<=|≤|<|\bmax(?:imo)?\b\.?|^ate\b)\s*:?\s*(?:de\s+)?({NUMBER})")
LOWER_BOUND = re.compile(rf"(?:>=|≥|>|\bmin(?:imo)?\b\.?)\s*:?\s*(?:de\s+)?({NUMBER})")
PLUS_MINUS = re.compile(rf"^({NUMBER})\s*(?:±|\+/-)\s*({NUMBER})")
RANGE = re.compile(rf"^(?:de\s+|entre\s+)?({NUMBER})\s*(?:a|ate|e|-|–)\s*({NUMBER})")
# Só "número" ou "número unidade": "< 0,5", "10 a 12" e "Ausente" não são comparáveis.
MEASURED = re.compile(rf"({NUMBER})(?!\s*(?:-|–|a|ate)\s*\d)(?:\s*[^\d\s<>].*)?")


def is_out_of_limit(parameter: ReportParameter) -> bool:
    """Compara medição e limite; se não forem numéricos, usa o status escrito no laudo."""
    measured = MEASURED.fullmatch(normalize_text(parameter.measured_value))
    value = _parse_number(measured[1]) if measured else None
    if value is not None and parameter.reference_limit:
        within = _within_limit(value, normalize_text(parameter.reference_limit))
        if within is not None:
            return not within
    return parameter.status == "out_of_limit"


def _within_limit(value: Decimal, limit: str) -> bool | None:
    upper, lower = UPPER_BOUND.search(limit), LOWER_BOUND.search(limit)
    if upper or lower:
        checks = []
        if upper:
            bound = _parse_number(upper[1])
            strict = upper[0].startswith("<") and not upper[0].startswith("<=")
            checks.append(None if bound is None else value < bound if strict else value <= bound)
        if lower:
            bound = _parse_number(lower[1])
            strict = lower[0].startswith(">") and not lower[0].startswith(">=")
            checks.append(None if bound is None else value > bound if strict else value >= bound)
        return None if None in checks else all(checks)
    if match := PLUS_MINUS.search(limit):
        center, delta = _parse_number(match[1]), _parse_number(match[2])
        return None if center is None or delta is None else abs(value - center) <= delta
    if match := RANGE.search(limit):
        low, high = _parse_number(match[1]), _parse_number(match[2])
        return None if low is None or high is None else low <= value <= high
    return None


def _parse_number(raw: str) -> Decimal | None:
    """Lê números em formato brasileiro ou internacional; None se for ambíguo."""
    if "," in raw and "." in raw:
        decimal_separator = max(",", ".", key=raw.rfind)
    elif raw.count(",") > 1 or raw.count(".") > 1:
        decimal_separator = None  # só separadores de milhar: 1.234.567
    elif re.fullmatch(r"[-+]?[1-9]\d{0,2}\.\d{3}", raw):
        return None  # "1.500" pode ser mil e quinhentos ou um e meio
    else:
        decimal_separator = "," if "," in raw else "."
    integer, _, fraction = (
        raw.rpartition(decimal_separator)
        if decimal_separator and decimal_separator in raw
        else (raw, "", "")
    )
    return Decimal(f"{re.sub('[.,]', '', integer)}.{fraction or 0}")


STOPWORDS = {"de", "da", "do", "das", "dos", "e", "a", "o", "em", "no", "na"}


def _is_mentioned(name: str, conclusion: str) -> bool:
    """O nome (ou a sigla entre parênteses) aparece na conclusão, em qualquer ordem."""
    conclusion_words = set(re.findall(r"\w+", normalize_text(conclusion)))
    outside, inside = re.sub(r"\(.*?\)", " ", name), " ".join(re.findall(r"\((.*?)\)", name))
    for candidate in (outside, inside):
        words = set(re.findall(r"\w+", normalize_text(candidate))) - STOPWORDS
        if words and words <= conclusion_words:
            return True
    return False
