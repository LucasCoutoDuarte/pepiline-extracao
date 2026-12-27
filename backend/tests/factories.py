"""Dados válidos de cada tipo de documento; os testes alteram só o campo que interessa."""

import copy
import io

import pymupdf
from PIL import Image

from app.services.samples import SAMPLES

_BY_TYPE = {sample.doc_type: sample.data for sample in SAMPLES}


def invoice(**overrides) -> dict:
    return {**copy.deepcopy(_BY_TYPE["invoice"]), "total_amount": 7539.0, **overrides}


def contract(**overrides) -> dict:
    return {**copy.deepcopy(_BY_TYPE["contract"]), "end_date": "2027-02-28", **overrides}


def report(**overrides) -> dict:
    return {**copy.deepcopy(_BY_TYPE["technical_report"]), **overrides}


def parameter(**overrides) -> dict:
    return {
        "name": "Turbidez",
        "measured_value": "1,8",
        "unit": "uT",
        "reference_limit": "máx. 5,0",
        "status": "within_limit",
        **overrides,
    }


def text_pdf(text: str = "Nota fiscal de teste com texto selecionável, número 123") -> bytes:
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 50), text)
        return pdf.tobytes()


def png(color: str = "white") -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (60, 40), color).save(buffer, format="PNG")
    return buffer.getvalue()


def scanned_pdf(pages: int = 1) -> bytes:
    with pymupdf.open() as pdf:
        for _ in range(pages):
            page = pdf.new_page()
            page.insert_image(page.rect, stream=png("gray"))
        return pdf.tobytes()
