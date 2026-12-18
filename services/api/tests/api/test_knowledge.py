from httpx import AsyncClient

from tests.helpers import register


async def _add_faq(client: AsyncClient, question: str, answer: str) -> dict[str, object]:
    r = await client.post(
        "/api/v1/knowledge/documents", json={"kind": "faq", "question": question, "answer": answer}
    )
    assert r.status_code == 201, r.text
    body: dict[str, object] = r.json()
    return body


async def _search(client: AsyncClient, query: str) -> list[dict[str, object]]:
    r = await client.post("/api/v1/knowledge/search", json={"query": query})
    assert r.status_code == 200, r.text
    hits: list[dict[str, object]] = r.json()
    return hits


async def test_faq_and_text_documents_are_indexed_and_searchable(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    faq = await _add_faq(
        client, "What are your opening hours?", "We are open 9am to 6pm, Monday to Saturday."
    )
    assert faq["status"] == "ready" and faq["chunk_count"] == 1 and faq["kind"] == "faq"

    policy = await client.post(
        "/api/v1/knowledge/documents",
        json={
            "kind": "text",
            "title": "Cancellation policy",
            "content": "Cancel at least 24 hours before your visit to avoid a late fee.",
        },
    )
    assert policy.status_code == 201 and policy.json()["status"] == "ready"

    hours = await _search(client, "when are you open")
    assert hours and hours[0]["title"] == "What are your opening hours?"
    cancel = await _search(client, "late fee for cancelling")
    assert cancel and cancel[0]["title"] == "Cancellation policy"
    assert await _search(client, "zebra spaceship quantum") == []


async def test_uploads_are_validated(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    ok = await client.post(
        "/api/v1/knowledge/documents/upload",
        files={
            "file": (
                "menu.md",
                b"# Menu\n\nHaircut 600 rupees.\n\nColour 2800 rupees.",
                "text/markdown",
            )
        },
    )
    assert ok.status_code == 201
    assert ok.json()["kind"] == "file" and ok.json()["source_name"] == "menu.md"
    assert (await _search(client, "colour price"))[0]["title"] == "menu.md"

    cases = [
        ("evil.exe", b"MZ\x00\x00", 422),
        ("data.txt", b"has a \x00 nul byte", 422),
        ("empty.txt", b"   \n ", 422),
        ("latin.txt", "caf\xe9".encode("latin-1"), 422),
        ("big.txt", b"a" * 5_000_001, 413),
    ]
    for name, data, status in cases:
        r = await client.post(
            "/api/v1/knowledge/documents/upload", files={"file": (name, data, "text/plain")}
        )
        assert r.status_code == status, (name, r.text)


async def test_edit_reindexes_and_delete_removes_knowledge(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    doc = await client.post(
        "/api/v1/knowledge/documents",
        json={
            "kind": "text",
            "title": "Parking",
            "content": "Free parking is behind the building.",
        },
    )
    doc_id = doc.json()["id"]
    assert (await _search(client, "parking"))[0]["title"] == "Parking"

    edited = await client.patch(
        f"/api/v1/knowledge/documents/{doc_id}",
        json={"content": "Valet service is available at the front door."},
    )
    assert edited.status_code == 200 and edited.json()["status"] == "ready"
    assert await _search(client, "free parking behind building") == []  # old chunks are gone
    assert (await _search(client, "valet service"))[0]["document_id"] == doc_id

    reindexed = await client.post(f"/api/v1/knowledge/documents/{doc_id}/reindex")
    assert reindexed.json()["status"] == "ready"

    assert (await client.delete(f"/api/v1/knowledge/documents/{doc_id}")).status_code == 204
    assert await _search(client, "valet service") == []
    assert (await client.get("/api/v1/knowledge/documents")).json() == []


async def test_invalid_documents_are_rejected(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    for body in [
        {"kind": "text", "title": "", "content": "x"},
        {"kind": "text", "title": "T", "content": ""},
        {"kind": "faq", "question": "?", "answer": "a"},
        {"kind": "text", "title": "T", "content": "x" * 50_001},
        {"kind": "video", "title": "T"},
    ]:
        assert (await client.post("/api/v1/knowledge/documents", json=body)).status_code == 422, (
            body
        )
