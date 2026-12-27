"""Schemas de extração enviados ao LLM como Structured Outputs.

Todo campo é obrigatório (exigência do modo `strict`); o que pode faltar no documento é
anulável, para que o modelo responda `null` em vez de inventar um valor.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

DocumentType = Literal["invoice", "contract", "technical_report"]
ParameterStatus = Literal["within_limit", "out_of_limit", "not_evaluated"]


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, str_strip_whitespace=True)


class DocumentClassification(StrictSchema):
    doc_type: DocumentType


class InvoiceItem(StrictSchema):
    description: str
    quantity: float
    unit_price: float
    total_price: float


class Invoice(StrictSchema):
    document_number: str | None
    issue_date: date | None
    issuer_name: str | None
    issuer_tax_id: str | None
    recipient_name: str | None
    recipient_tax_id: str | None
    currency: str
    items: list[InvoiceItem]
    subtotal: float | None
    taxes: float | None
    total_amount: float


class ContractParty(StrictSchema):
    name: str
    tax_id: str | None
    role: str | None


class Contract(StrictSchema):
    contract_code: str | None
    title: str | None
    parties: list[ContractParty]
    start_date: date | None
    end_date: date | None
    total_value: float | None
    currency: str | None
    payment_terms: str | None
    obligations: list[str]
    termination_clauses: list[str]


class ReportParameter(StrictSchema):
    name: str
    measured_value: str
    unit: str | None
    reference_limit: str | None
    status: ParameterStatus


class TechnicalReport(StrictSchema):
    report_code: str | None
    issue_date: date | None
    subject: str | None
    responsible_name: str | None
    responsible_registration: str | None
    parameters: list[ReportParameter]
    conclusion: str | None


DocumentData = Invoice | Contract | TechnicalReport

SCHEMAS: dict[DocumentType, type[DocumentData]] = {
    "invoice": Invoice,
    "contract": Contract,
    "technical_report": TechnicalReport,
}
