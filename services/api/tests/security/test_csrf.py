from httpx import AsyncClient

from tests.helpers import PASSWORD, register


async def test_cross_site_origin_is_blocked_on_unsafe_methods(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    response = await client.post(
        "/api/v1/locations",
        json={"name": "Evil", "timezone": "UTC"},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "csrf_blocked"
    assert [x["name"] for x in (await client.get("/api/v1/locations")).json()] == ["Main"]


async def test_login_from_a_foreign_origin_is_blocked(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "a@example.com", "password": PASSWORD},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403


async def test_configured_web_origin_is_allowed(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    response = await client.post(
        "/api/v1/locations",
        json={"name": "Main", "timezone": "UTC"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert response.status_code == 201


async def test_safe_methods_ignore_origin(client: AsyncClient) -> None:
    response = await client.get("/health", headers={"Origin": "https://evil.example"})
    assert response.status_code == 200
