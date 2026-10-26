from httpx import AsyncClient


async def test_health_returns_ok_with_request_id(client: AsyncClient) -> None:
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-ID"]


async def test_request_ids_are_unique(client: AsyncClient) -> None:
    a = await client.get("/health")
    b = await client.get("/health")
    assert a.headers["X-Request-ID"] != b.headers["X-Request-ID"]
