"""Ingestão: valida o arquivo e o converte em texto e/ou imagens para o LLM."""

import base64
import io
from dataclasses import dataclass, field
from pathlib import PurePath
from threading import Lock

import pymupdf
from PIL import Image, ImageOps

from app.core.errors import FileTooLargeError, UnreadableFileError, UnsupportedFileError

MIME_BY_EXTENSION = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}
MAGIC_BY_MIME = {
    "application/pdf": b"%PDF-",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/jpeg": b"\xff\xd8\xff",
}
MAX_IMAGE_SIDE = 2000
RENDER_DPI = 150
# Página com menos texto que isto e com conteúdo gráfico é tratada como escaneada.
MIN_TEXT_CHARS = 30

# O PyMuPDF não é thread-safe e as rotas síncronas rodam em um pool de threads.
PYMUPDF_LOCK = Lock()


@dataclass
class ExtractedContent:
    text: str = ""
    images: list[str] = field(default_factory=list)  # data URLs em base64


def validate_file(file_name: str, content_type: str | None, data: bytes, max_mb: int) -> str:
    """Confere extensão, MIME declarado, assinatura e tamanho; devolve o MIME type."""
    mime = MIME_BY_EXTENSION.get(PurePath(file_name).suffix.lower())
    if mime is None:
        raise UnsupportedFileError("Extensão não suportada. Envie .pdf, .png, .jpg ou .jpeg.")
    if content_type != mime:
        raise UnsupportedFileError(
            f"O tipo declarado ({content_type}) não corresponde à extensão do arquivo ({mime})."
        )
    if len(data) > max_mb * 1024 * 1024:
        raise FileTooLargeError(f"O arquivo excede o limite de {max_mb} MB.")
    if not data.startswith(MAGIC_BY_MIME[mime]):
        raise UnsupportedFileError("O conteúdo do arquivo não corresponde à sua extensão.")
    return mime


def extract_content(data: bytes, mime: str, max_scanned_pages: int) -> ExtractedContent:
    if mime == "application/pdf":
        return _extract_pdf(data, max_scanned_pages)
    return ExtractedContent(images=[_encode_image(data)])


def _extract_pdf(data: bytes, max_scanned_pages: int) -> ExtractedContent:
    texts: list[str] = []
    images: list[str] = []
    with PYMUPDF_LOCK:
        try:
            with pymupdf.open(stream=data, filetype="pdf") as pdf:
                if pdf.needs_pass:
                    raise UnreadableFileError("O PDF está protegido por senha.")
                for number, page in enumerate(pdf, start=1):
                    text = page.get_text().strip()
                    if text:
                        texts.append(f"--- Página {number} ---\n{text}")
                    if len(text) < MIN_TEXT_CHARS and (page.get_images() or page.get_drawings()):
                        if len(images) == max_scanned_pages:
                            raise UnreadableFileError(
                                f"O PDF tem mais de {max_scanned_pages} páginas escaneadas."
                            )
                        images.append(_render_page(page))
        except (pymupdf.FileDataError, pymupdf.mupdf.FzErrorBase) as exc:
            raise UnreadableFileError("O PDF está corrompido ou não pôde ser lido.") from exc
    if not texts and not images:
        raise UnreadableFileError("O PDF não tem conteúdo legível.")
    return ExtractedContent(text="\n\n".join(texts), images=images)


def _render_page(page: pymupdf.Page) -> str:
    zoom = min(RENDER_DPI / 72, MAX_IMAGE_SIDE / max(page.rect.width, page.rect.height))
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
    return _data_url(pixmap.tobytes("jpeg"))


def _encode_image(data: bytes) -> str:
    try:
        with Image.open(io.BytesIO(data)) as original:
            image = ImageOps.exif_transpose(original).convert("RGB")
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as exc:
        raise UnreadableFileError("A imagem está corrompida ou não pôde ser lida.") from exc
    image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=90)
    return _data_url(buffer.getvalue())


def _data_url(jpeg: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(jpeg).decode("ascii")
