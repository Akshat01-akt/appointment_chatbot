"""PDF and Word uploads, and search by the configured embedding provider."""

import io
import zipfile
from typing import Any

import docx
import pytest
from httpx import AsyncClient
from pypdf import PdfReader, PdfWriter

from app.ai.providers import factory
from tests.helpers import register

UPLOAD = "/api/v1/knowledge/documents/upload"


def pdf(*pages: str) -> bytes:
    """A minimal real PDF with one line of text per page ("" gives a page with no text)."""
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    kids = []
    for text in pages:
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET" if text else ""
        page = len(objects) + 1
        kids.append(f"{page} 0 R")
        objects.append(
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {page + 1} 0 R >>"
        )
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    objects[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>"
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n".encode("latin-1")
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return out


def locked_pdf() -> bytes:
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf("secret"))))
    writer.encrypt("password", algorithm="RC4-128")
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def word() -> bytes:
    document = docx.Document()
    document.add_paragraph("Wheelchair access is through the side entrance.")
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = "Denture repair"
    table.rows[0].cells[1].text = "1500 rupees"
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def bomb() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", b"0" * 60_000_000)
    return out.getvalue()


async def _upload(client: AsyncClient, name: str, data: bytes) -> tuple[int, dict[str, Any]]:
    r = await client.post(UPLOAD, files={"file": (name, data, "application/octet-stream")})
    return r.status_code, r.json()


async def _search(client: AsyncClient, query: str) -> list[dict[str, Any]]:
    r = await client.post("/api/v1/knowledge/search", json={"query": query})
    assert r.status_code == 200, r.text
    hits: list[dict[str, Any]] = r.json()
    return hits


async def test_a_pdf_is_read_and_searchable(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    status, body = await _upload(
        client, "guide.PDF", pdf("Sedation is offered on Fridays.", "Second page.")
    )
    assert status == 201, body
    assert body["status"] == "ready" and body["source_name"] == "guide.PDF"
    assert (
        "Sedation is offered on Fridays." in body["content"] and "Second page." in body["content"]
    )
    assert (await _search(client, "sedation fridays"))[0]["title"] == "guide.PDF"


async def test_a_word_file_keeps_paragraphs_and_tables(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    status, body = await _upload(client, "access.docx", word())
    assert status == 201, body
    assert "Wheelchair access" in body["content"]
    assert "Denture repair | 1500 rupees" in body["content"]


@pytest.mark.parametrize(
    ("name", "data", "status", "code"),
    [
        ("scan.pdf", pdf(""), 422, "no_text"),
        ("locked.pdf", locked_pdf(), 422, "encrypted_file"),
        ("broken.pdf", b"%PDF-1.4 not really", 422, "unreadable_file"),
        ("broken.docx", b"PK not really", 422, "unreadable_file"),
        ("bomb.docx", bomb(), 413, "file_too_large"),
        ("long.pdf", pdf(*["page"] * 101), 413, "too_many_pages"),
        ("long.txt", b"a" * 200_001, 422, "content_too_long"),
        ("huge.pdf", b"a" * 5_000_001, 413, "file_too_large"),
        ("old.doc", b"word", 422, "unsupported_file"),
    ],
)
async def test_files_that_cannot_be_used_are_refused_with_a_reason(
    client: AsyncClient, name: str, data: bytes, status: int, code: str
) -> None:
    await register(client, "a@example.com", "Alpha")
    got, body = await _upload(client, name, data)
    assert (got, body["error"]["code"]) == (status, code), body
    assert (await client.get("/api/v1/knowledge/documents")).json() == []


class BrokenEmbeddings:
    dimensions = 256
    min_score = 0.15

    async def embed(self, texts: list[str]) -> list[list[float]]:
        raise RuntimeError("provider down")


async def test_search_gives_nothing_rather_than_failing_when_the_provider_is_down(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await register(client, "a@example.com", "Alpha")
    monkeypatch.setattr(factory, "_embeddings", BrokenEmbeddings())
    assert await _search(client, "parking") == []
