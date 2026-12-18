"""Turn an uploaded file into plain text. Files come from clinic admins but are still untrusted:
every format is size-checked before and while it is read."""

import io
import zipfile

import docx
from docx.table import Table
from pypdf import PdfReader

from app.core.errors import AppError

MAX_UPLOAD_BYTES = 5_000_000
MAX_CONTENT_CHARS = 200_000
MAX_PDF_PAGES = 100
MAX_PDF_PAGE_BYTES = 5_000_000  # decompressed drawing instructions of one page
MAX_DOCX_UNPACKED_BYTES = 50_000_000
ALLOWED_UPLOAD_SUFFIXES = (".txt", ".md", ".pdf", ".docx")


def _too_long() -> AppError:
    return AppError(
        422,
        "content_too_long",
        f"Files can hold up to {MAX_CONTENT_CHARS} characters of text. Split this one.",
    )


def _unreadable() -> AppError:
    return AppError(422, "unreadable_file", "This file is damaged or is not what its name says.")


def _join(parts: list[str]) -> str:
    return "\n\n".join(p.strip() for p in parts if p.strip())


def _pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    if reader.is_encrypted:
        raise AppError(422, "encrypted_file", "This PDF has a password. Save a copy without one.")
    if len(reader.pages) > MAX_PDF_PAGES:
        raise AppError(413, "too_many_pages", f"PDF files can have up to {MAX_PDF_PAGES} pages.")
    pages: list[str] = []
    length = 0
    for page in reader.pages:
        contents = page.get_contents()
        if contents is not None and len(contents.get_data()) > MAX_PDF_PAGE_BYTES:
            raise AppError(413, "file_too_large", "A page in this PDF is too large to read.")
        pages.append(page.extract_text())
        length += len(pages[-1])
        if length > MAX_CONTENT_CHARS:
            raise _too_long()
    return _join(pages)


def _docx_text(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(i.file_size for i in archive.infolist()) > MAX_DOCX_UNPACKED_BYTES:
            raise AppError(413, "file_too_large", "This Word file is too large to read.")
    parts: list[str] = []
    for block in docx.Document(io.BytesIO(data)).iter_inner_content():
        if isinstance(block, Table):
            rows = (" | ".join(c.text.strip() for c in row.cells) for row in block.rows)
            parts.append("\n".join(rows))
        else:
            parts.append(block.text)
    return _join(parts)


def _plain_text(data: bytes) -> str:
    if b"\x00" in data:
        raise AppError(422, "unsupported_file", "This file does not look like plain text.")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        raise AppError(422, "unsupported_file", "Text files must be UTF-8.") from None


def extract_text(filename: str, data: bytes) -> str:
    """Validate an uploaded file and return its text."""
    name = filename.lower()
    if not name.endswith(ALLOWED_UPLOAD_SUFFIXES):
        raise AppError(422, "unsupported_file", "Upload a .pdf, .docx, .txt or .md file.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise AppError(
            413, "file_too_large", f"Files can be up to {MAX_UPLOAD_BYTES // 1_000_000} MB."
        )
    if name.endswith((".pdf", ".docx")):
        read = _pdf_text if name.endswith(".pdf") else _docx_text
        try:
            text = read(data)
        except AppError:
            raise
        except Exception:  # the parsers raise many unrelated types on damaged input
            raise _unreadable() from None
        # PostgreSQL cannot store NUL or lone surrogates, which broken fonts can produce.
        text = text.replace("\x00", "").encode("utf-8", "ignore").decode("utf-8")
        if not text.strip():
            raise AppError(
                422, "no_text", "No text was found. Scanned pages (pictures) cannot be read yet."
            )
    else:
        text = _plain_text(data)
        if not text.strip():
            raise AppError(422, "empty_file", "This file is empty.")
    if len(text) > MAX_CONTENT_CHARS:
        raise _too_long()
    return text
