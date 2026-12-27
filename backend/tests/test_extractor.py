import base64
import io

import pymupdf
import pytest
from PIL import Image

from app.core.errors import FileTooLargeError, UnreadableFileError, UnsupportedFileError
from app.services.extractor import extract_content, validate_file
from tests import factories

PDF = "application/pdf"


@pytest.mark.parametrize(
    ("name", "content_type", "data"),
    [
        ("a.pdf", PDF, b"%PDF-1.7"),
        ("A.PDF", PDF, b"%PDF-1.7"),
        ("a.png", "image/png", factories.png()),
        ("a.jpg", "image/jpeg", b"\xff\xd8\xff\xe0"),
        ("a.jpeg", "image/jpeg", b"\xff\xd8\xff\xe0"),
    ],
)
def test_accepts_supported_files(name, content_type, data):
    assert validate_file(name, content_type, data, max_mb=1) == content_type


@pytest.mark.parametrize(
    ("name", "content_type", "data", "error"),
    [
        ("a.exe", PDF, b"%PDF-", UnsupportedFileError),
        ("pdf", PDF, b"%PDF-", UnsupportedFileError),
        ("a.pdf", "text/html", b"%PDF-", UnsupportedFileError),
        ("a.pdf", None, b"%PDF-", UnsupportedFileError),
        ("a.pdf", PDF, b"MZ executavel", UnsupportedFileError),
        ("a.pdf", PDF, b"", UnsupportedFileError),
        ("a.pdf", PDF, b"%PDF-" + b"0" * 1024 * 1024, FileTooLargeError),
    ],
)
def test_rejects_invalid_files(name, content_type, data, error):
    with pytest.raises(error):
        validate_file(name, content_type, data, max_mb=1)


def test_pdf_with_text_is_read_per_page_without_images():
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((50, 50), "Primeira página com bastante texto selecionável")
        pdf.new_page().insert_text((50, 50), "Segunda página com bastante texto selecionável")
        content = extract_content(pdf.tobytes(), PDF, 5)
    assert content.images == []
    assert "--- Página 1 ---\nPrimeira" in content.text
    assert "--- Página 2 ---\nSegunda" in content.text


def test_scanned_pdf_becomes_base64_jpeg():
    content = extract_content(factories.scanned_pdf(), PDF, 5)
    assert content.text == ""
    prefix, encoded = content.images[0].split(",")
    assert prefix == "data:image/jpeg;base64"
    assert Image.open(io.BytesIO(base64.b64decode(encoded))).format == "JPEG"


def test_scanned_pdf_over_page_limit_is_rejected():
    with pytest.raises(UnreadableFileError, match="mais de 2 páginas"):
        extract_content(factories.scanned_pdf(pages=3), PDF, 2)


def test_blank_corrupt_and_encrypted_pdfs_are_rejected():
    with pymupdf.open() as pdf:
        pdf.new_page()
        blank = pdf.tobytes()
        encrypted = pdf.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
    for data, message in [(blank, "conteúdo"), (b"%PDF-lixo", "lido"), (encrypted, "senha")]:
        with pytest.raises(UnreadableFileError, match=message):
            extract_content(data, PDF, 5)


def test_large_image_is_downscaled():
    buffer = io.BytesIO()
    Image.new("RGBA", (4000, 1000)).save(buffer, format="PNG")
    content = extract_content(buffer.getvalue(), "image/png", 5)
    image = Image.open(io.BytesIO(base64.b64decode(content.images[0].split(",")[1])))
    assert image.size == (2000, 500)


def test_corrupt_image_is_rejected():
    with pytest.raises(UnreadableFileError):
        extract_content(factories.png()[:30], "image/png", 5)
