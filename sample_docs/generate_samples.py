"""Gera os 3 PDFs de demonstração nesta pasta.

Uso (com o ambiente virtual do backend ativo): python sample_docs/generate_samples.py
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "backend"))

from app.services.samples import SAMPLES, render_pdf  # noqa: E402

for sample in SAMPLES:
    path = HERE / sample.file_name
    path.write_bytes(render_pdf(sample))
    print(f"Gerado: {path.relative_to(HERE.parent)}")
