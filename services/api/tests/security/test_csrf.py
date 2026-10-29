from httpx import AsyncClient

from tests.helpers import PASSWORD, ClientFactory, register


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


async def test_patient_endpoints_with_a_cookie_session_refuse_foreign_origins(
    client_factory: ClientFactory,
) -> None:
    """The widget endpoints are public and cookie-less, but /patient/* acts on a signed-in patient."""
    from tests.chat_helpers import published_salon, slug_of

    owner, visitor = client_factory(), client_factory()
    await published_salon(owner)
    slug = await slug_of(owner)
    evil = {"Origin": "https://evil.example"}
    for path, body in (
        ("patient/otp", {"email": "a@example.com"}),
        ("patient/verify", {"email": "a@example.com", "code": "123456"}),
        ("patient/logout", None),
        ("patient/appointments", {}),
        ("patient/appointments/00000000-0000-0000-0000-000000000000/cancel", {}),
    ):
        r = await visitor.post(f"/api/v1/public/{slug}/{path}", json=body, headers=evil)
        assert r.status_code == 403 and r.json()["error"]["code"] == "csrf_blocked", path

    # The embeddable chat and the call-back form stay open to other sites by design.
    open_ = await visitor.post(
        f"/api/v1/public/{slug}/callback-request",
        json={"name": "A", "phone": "12345", "consent": True},
        headers=evil,
    )
    assert open_.status_code == 202
