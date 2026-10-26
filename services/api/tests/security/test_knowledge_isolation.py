import uuid

from tests.helpers import ClientFactory, register


async def test_retrieval_and_documents_never_cross_tenants(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")

    secret = await a.post(
        "/api/v1/knowledge/documents",
        json={
            "kind": "text",
            "title": "Alpha pricing",
            "content": "Our secret wholesale price for haircuts is 100 rupees.",
        },
    )
    doc_id = secret.json()["id"]

    # Same query from the other tenant finds nothing, even though the words match exactly.
    hits = await b.post(
        "/api/v1/knowledge/search", json={"query": "secret wholesale price haircuts"}
    )
    assert hits.json() == []
    assert (
        await a.post("/api/v1/knowledge/search", json={"query": "secret wholesale price haircuts"})
    ).json() != []

    assert (await b.get("/api/v1/knowledge/documents")).json() == []
    for method, path in [
        ("get", f"/api/v1/knowledge/documents/{doc_id}"),
        ("patch", f"/api/v1/knowledge/documents/{doc_id}"),
        ("post", f"/api/v1/knowledge/documents/{doc_id}/reindex"),
        ("delete", f"/api/v1/knowledge/documents/{doc_id}"),
        ("get", f"/api/v1/knowledge/documents/{uuid.uuid4()}"),
    ]:
        kwargs = {"json": {"content": "tampered"}} if method == "patch" else {}
        r = await getattr(b, method)(path, **kwargs)
        assert r.status_code == 404, (method, path)

    # Still intact for its owner.
    assert (
        (await a.get(f"/api/v1/knowledge/documents/{doc_id}"))
        .json()["content"]
        .startswith("Our secret")
    )


async def test_unauthenticated_access_is_refused(client_factory: ClientFactory) -> None:
    c = client_factory()
    assert (await c.get("/api/v1/knowledge/documents")).status_code == 401
    assert (await c.post("/api/v1/knowledge/search", json={"query": "x"})).status_code == 401
