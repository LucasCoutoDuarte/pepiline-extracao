"""Três documentos fictícios de demonstração: o PDF e os dados que um LLM extrairia dele."""

from dataclasses import dataclass
from typing import Any

import pymupdf

from app.schemas.documents import DocumentType
from app.services.extractor import PYMUPDF_LOCK

INK = (0.12, 0.14, 0.18)
MUTED = (0.42, 0.45, 0.5)
RULE = (0.75, 0.77, 0.8)
LEFT, RIGHT = 56, 539


@dataclass(frozen=True)
class Sample:
    file_name: str
    doc_type: DocumentType
    title: str
    # Cada seção tem um título e linhas; uma linha é um texto ou uma tupla de colunas.
    sections: list[tuple[str, list[str | tuple[str, ...]]]]
    data: dict[str, Any]


SAMPLES = [
    # Erro intencional: 7.180,00 + 359,00 = 7.539,00, mas o total impresso é 7.639,00.
    Sample(
        file_name="nota_fiscal_erro_soma.pdf",
        doc_type="invoice",
        title="NOTA FISCAL Nº 000.018.427",
        sections=[
            ("Dados da nota", [("Data de emissão", "12/03/2026"), ("Moeda", "BRL (R$)")]),
            (
                "Emitente",
                [
                    ("Razão social", "Aurora Suprimentos Industriais Ltda."),
                    ("CNPJ", "11.222.333/0001-81"),
                ],
            ),
            (
                "Destinatário",
                [
                    ("Razão social", "Metalúrgica Serra Azul S.A."),
                    ("CNPJ", "11.444.777/0001-61"),
                ],
            ),
            (
                "Itens",
                [
                    ("Descrição", "Qtd.", "Preço unit.", "Total"),
                    ("Bomba centrífuga 2 CV", "4", "1.250,00", "5.000,00"),
                    ("Válvula de esfera 1 pol.", "10", "89,90", "899,00"),
                    ("Manômetro digital 0-10 bar", "2", "640,50", "1.281,00"),
                ],
            ),
            (
                "Totais",
                [
                    ("Subtotal", "R$ 7.180,00"),
                    ("Impostos (IPI 5%)", "R$ 359,00"),
                    ("Valor total da nota", "R$ 7.639,00"),
                ],
            ),
        ],
        data={
            "document_number": "000.018.427",
            "issue_date": "2026-03-12",
            "issuer_name": "Aurora Suprimentos Industriais Ltda.",
            "issuer_tax_id": "11.222.333/0001-81",
            "recipient_name": "Metalúrgica Serra Azul S.A.",
            "recipient_tax_id": "11.444.777/0001-61",
            "currency": "BRL",
            "items": [
                {
                    "description": "Bomba centrífuga 2 CV",
                    "quantity": 4,
                    "unit_price": 1250.0,
                    "total_price": 5000.0,
                },
                {
                    "description": "Válvula de esfera 1 pol.",
                    "quantity": 10,
                    "unit_price": 89.9,
                    "total_price": 899.0,
                },
                {
                    "description": "Manômetro digital 0-10 bar",
                    "quantity": 2,
                    "unit_price": 640.5,
                    "total_price": 1281.0,
                },
            ],
            "subtotal": 7180.0,
            "taxes": 359.0,
            "total_amount": 7639.0,
        },
    ),
    # Erro intencional: o término é anterior ao início da vigência.
    Sample(
        file_name="contrato_data_inconsistente.pdf",
        doc_type="contract",
        title="CONTRATO DE MANUTENÇÃO PREDIAL",
        sections=[
            ("Identificação", [("Código", "CT-2026-0142")]),
            (
                "Partes",
                [
                    ("Contratante", "Condomínio Edifício Ipê Amarelo"),
                    ("CNPJ", "11.444.777/0001-61"),
                    ("Contratada", "Vértice Manutenção Ltda."),
                    ("CNPJ", "11.222.333/0001-81"),
                ],
            ),
            ("Vigência", [("Início", "01/03/2026"), ("Término", "28/02/2025")]),
            (
                "Valor e pagamento",
                [
                    ("Valor total", "R$ 48.000,00"),
                    ("Condições", "12 parcelas mensais de R$ 4.000,00, no dia 10."),
                ],
            ),
            (
                "Obrigações",
                [
                    "1. A contratada fará visitas preventivas mensais.",
                    "2. A contratada atenderá emergências em até 4 horas.",
                    "3. A contratante garantirá acesso às áreas técnicas.",
                ],
            ),
            (
                "Rescisão",
                [
                    "1. Qualquer parte pode rescindir com aviso prévio de 30 dias.",
                    "2. O atraso superior a 60 dias autoriza a rescisão imediata.",
                ],
            ),
        ],
        data={
            "contract_code": "CT-2026-0142",
            "title": "Contrato de Manutenção Predial",
            "parties": [
                {
                    "name": "Condomínio Edifício Ipê Amarelo",
                    "tax_id": "11.444.777/0001-61",
                    "role": "Contratante",
                },
                {
                    "name": "Vértice Manutenção Ltda.",
                    "tax_id": "11.222.333/0001-81",
                    "role": "Contratada",
                },
            ],
            "start_date": "2026-03-01",
            "end_date": "2025-02-28",
            "total_value": 48000.0,
            "currency": "BRL",
            "payment_terms": "12 parcelas mensais de R$ 4.000,00, no dia 10.",
            "obligations": [
                "A contratada fará visitas preventivas mensais.",
                "A contratada atenderá emergências em até 4 horas.",
                "A contratante garantirá acesso às áreas técnicas.",
            ],
            "termination_clauses": [
                "Qualquer parte pode rescindir com aviso prévio de 30 dias.",
                "O atraso superior a 60 dias autoriza a rescisão imediata.",
            ],
        },
    ),
    Sample(
        file_name="laudo_tecnico_valido.pdf",
        doc_type="technical_report",
        title="LAUDO TÉCNICO DE POTABILIDADE",
        sections=[
            (
                "Identificação",
                [
                    ("Código", "LT-2026-0087"),
                    ("Data de emissão", "20/02/2026"),
                    ("Objeto", "Água do reservatório superior, bloco B"),
                ],
            ),
            (
                "Responsável técnico",
                [("Nome", "Helena Prado Nogueira"), ("Registro", "CRQ-IV 04412345")],
            ),
            (
                "Parâmetros",
                [
                    ("Parâmetro", "Resultado", "Limite", "Situação"),
                    ("pH", "7,2", "6,0 a 9,0", "Conforme"),
                    ("Turbidez (uT)", "1,8", "máx. 5,0", "Conforme"),
                    ("Cloro residual livre (mg/L)", "0,9", "0,2 a 5,0", "Conforme"),
                    ("Escherichia coli", "Ausente", "Ausente", "Conforme"),
                ],
            ),
            (
                "Conclusão",
                ["A amostra atende aos limites de potabilidade em todos os parâmetros avaliados."],
            ),
        ],
        data={
            "report_code": "LT-2026-0087",
            "issue_date": "2026-02-20",
            "subject": "Água do reservatório superior, bloco B",
            "responsible_name": "Helena Prado Nogueira",
            "responsible_registration": "CRQ-IV 04412345",
            "parameters": [
                {
                    "name": "pH",
                    "measured_value": "7,2",
                    "unit": None,
                    "reference_limit": "6,0 a 9,0",
                    "status": "within_limit",
                },
                {
                    "name": "Turbidez",
                    "measured_value": "1,8",
                    "unit": "uT",
                    "reference_limit": "máx. 5,0",
                    "status": "within_limit",
                },
                {
                    "name": "Cloro residual livre",
                    "measured_value": "0,9",
                    "unit": "mg/L",
                    "reference_limit": "0,2 a 5,0",
                    "status": "within_limit",
                },
                {
                    "name": "Escherichia coli",
                    "measured_value": "Ausente",
                    "unit": None,
                    "reference_limit": "Ausente",
                    "status": "within_limit",
                },
            ],
            "conclusion": (
                "A amostra atende aos limites de potabilidade em todos os parâmetros avaliados."
            ),
        },
    ),
]


def render_pdf(sample: Sample) -> bytes:
    """Desenha o PDF. A saída é determinística, então o hash SHA-256 não muda entre execuções."""
    with PYMUPDF_LOCK, pymupdf.open() as pdf:
        page = pdf.new_page(width=595, height=842)
        page.insert_text((LEFT, 70), sample.title, fontname="hebo", fontsize=17, color=INK)
        page.insert_text(
            (LEFT, 88), "Documento fictício para demonstração", fontsize=9, color=MUTED
        )
        y = 122
        for heading, rows in sample.sections:
            page.insert_text((LEFT, y), heading, fontname="hebo", fontsize=11, color=INK)
            page.draw_line((LEFT, y + 6), (RIGHT, y + 6), color=RULE, width=0.7)
            y += 23
            for row in rows:
                cells = (row,) if isinstance(row, str) else row
                columns = (LEFT, 290, 370, 460) if len(cells) == 4 else (LEFT, 190)
                for x, cell in zip(columns, cells, strict=False):
                    page.insert_text((x, y), cell, fontsize=10, color=INK)
                y += 17
            y += 16
        return pdf.tobytes(garbage=3, deflate=True, no_new_id=True)
