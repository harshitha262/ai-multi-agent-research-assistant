"""
Document loader service.

Responsible for turning an uploaded file (PDF / DOCX / TXT) on disk into
plain text that can then be chunked and embedded by the RAG pipeline.
Kept isolated from the RAG agent so it can be unit tested / reused
independently (e.g. by the Report agent).
"""
from pathlib import Path

from pypdf import PdfReader
from docx import Document as DocxDocument

from backend.core.logging_config import logger


SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def load_text_from_file(filepath: str) -> str:
    """Extract raw text from a supported document type.

    Raises ValueError for unsupported extensions so callers can return a
    clean 4xx error instead of a stack trace.
    """
    path = Path(filepath)
    ext = path.suffix.lower()

    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type: {ext}. Supported: {sorted(SUPPORTED_EXTENSIONS)}")

    try:
        if ext == ".pdf":
            return _load_pdf(path)
        elif ext == ".docx":
            return _load_docx(path)
        else:  # .txt / .md
            return path.read_text(encoding="utf-8", errors="ignore")
    except Exception as exc:
        logger.exception(f"Failed to extract text from {filepath}")
        raise ValueError(f"Could not read document: {exc}") from exc


def _load_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    pages_text = []
    for i, page in enumerate(reader.pages):
        text = page.extract_text() or ""
        pages_text.append(f"\n[Page {i + 1}]\n{text}")
    return "\n".join(pages_text)


def _load_docx(path: Path) -> str:
    doc = DocxDocument(str(path))
    paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
    # Also pull text out of tables, which python-docx's `.paragraphs` skips.
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text for cell in row.cells)
            if row_text.strip():
                paragraphs.append(row_text)
    return "\n".join(paragraphs)
