from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import text

from app.db.session import get_engine
from tests.helpers import PASSWORD, ClientFactory, Outbox, register, token_from, verify_email


async def test_register_creates_user_org_and_owner_session(client: AsyncClient) -> None:
    user = await register(client, "Owner@Example.com", "Glow Salon")
    assert user["email"] == "owner@example.com"
    assert user["email_verified"] is False
    assert "password" not in str(user)

    me = (await client.get("/api/v1/auth/me")).json()
    assert [m["role"] for m in me["memberships"]] == ["owner"]
    assert me["memberships"][0]["organization_name"] == "Glow Salon"
    assert me["memberships"][0]["organization_slug"] == "glow-salon"


async def test_session_cookie_is_httponly_and_lax(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "a@example.com", "password": PASSWORD, "full_name": "A"},
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


async def test_raw_session_token_is_never_stored(client: AsyncClient) -> None:
    await register(client, "a@example.com")
    raw = client.cookies["session"]
    async with get_engine().connect() as conn:
        stored = (await conn.execute(text("SELECT token_hash FROM sessions"))).scalars().all()
    assert stored and raw not in stored


async def test_register_without_organization_has_no_memberships(client: AsyncClient) -> None:
    await register(client, "invitee@example.com")
    me = (await client.get("/api/v1/auth/me")).json()
    assert me["memberships"] == []


async def test_duplicate_email_is_rejected(client: AsyncClient) -> None:
    await register(client, "a@example.com", "One")
    response = await client.post(
        "/api/v1/auth/register",
        json={"email": "A@example.com", "password": PASSWORD, "full_name": "Again"},
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


async def test_legacy_browser_timezone_names_are_accepted(client: AsyncClient) -> None:
    # Browsers report e.g. "Asia/Calcutta"; slim container images lack legacy tz links.
    await register(client, "a@example.com", "Alpha", timezone="Asia/Calcutta")
    assert (await client.get("/api/v1/organizations/me")).json()["timezone"] == "Asia/Calcutta"


async def test_weak_password_and_bad_timezone_use_stable_error_format(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "a@example.com",
            "password": "short",
            "full_name": "A",
            "timezone": "Mars/Base",
        },
    )
    assert response.status_code == 422
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert {d["field"] for d in error["details"]} == {"password", "timezone"}


async def test_login_succeeds_and_failures_are_indistinguishable(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    await register(owner, "a@example.com", "One")

    ok = client_factory()
    response = await ok.post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": PASSWORD}
    )
    assert response.status_code == 200
    assert (await ok.get("/api/v1/auth/me")).status_code == 200

    wrong = await ok.post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": "wrong password!!"}
    )
    unknown = await ok.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


async def test_logout_revokes_the_session_server_side(client: AsyncClient) -> None:
    await register(client, "a@example.com")
    stolen = client.cookies["session"]

    assert (await client.post("/api/v1/auth/logout")).status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 401

    client.cookies.set("session", stolen)  # replaying the old cookie must not work
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_unauthenticated_request_is_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


async def test_verify_email_is_single_use(client: AsyncClient, outbox: Outbox) -> None:
    await register(client, "a@example.com")
    token = token_from(outbox, "a@example.com", "Verify")

    first = await client.post("/api/v1/auth/verify-email", json={"token": token})
    second = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert first.status_code == 204
    assert second.status_code == 400
    assert (await client.get("/api/v1/auth/me")).json()["user"]["email_verified"] is True


async def test_invalid_and_expired_tokens_are_rejected(client: AsyncClient, outbox: Outbox) -> None:
    await register(client, "a@example.com")
    bad = await client.post("/api/v1/auth/verify-email", json={"token": "x" * 30})
    assert bad.status_code == 400

    token = token_from(outbox, "a@example.com", "Verify")
    async with get_engine().begin() as conn:
        await conn.execute(
            text("UPDATE email_tokens SET expires_at = :t"),
            {"t": datetime.now(UTC) - timedelta(minutes=1)},
        )
    expired = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert expired.status_code == 400


async def test_resend_verification_sends_a_new_email(client: AsyncClient, outbox: Outbox) -> None:
    await register(client, "a@example.com")
    before = len(outbox)
    assert (await client.post("/api/v1/auth/resend-verification")).status_code == 204
    assert len(outbox) == before + 1

    await verify_email(client, outbox, "a@example.com")
    assert (await client.post("/api/v1/auth/resend-verification")).status_code == 204
    assert len(outbox) == before + 1  # already verified: nothing sent


async def test_forgot_password_does_not_reveal_accounts(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "a@example.com")
    outbox.clear()

    known = await client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    unknown = await client.post("/api/v1/auth/forgot-password", json={"email": "z@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert [m.to for m in outbox] == ["a@example.com"]


async def test_reset_password_changes_password_and_ends_all_sessions(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    session_a = client_factory()
    await register(session_a, "a@example.com")
    await session_a.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    token = token_from(outbox, "a@example.com", "Reset")

    other = client_factory()
    new_password = "a brand new passphrase"
    reset = await other.post(
        "/api/v1/auth/reset-password", json={"token": token, "new_password": new_password}
    )
    assert reset.status_code == 204

    assert (await session_a.get("/api/v1/auth/me")).status_code == 401  # old session revoked
    old = await other.post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": PASSWORD}
    )
    new = await other.post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": new_password}
    )
    assert old.status_code == 401
    assert new.status_code == 200

    reuse = await other.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "yet another passphrase"},
    )
    assert reuse.status_code == 400


async def test_suspended_user_cannot_log_in_or_use_existing_session(
    client_factory: ClientFactory,
) -> None:
    first = client_factory()
    await register(first, "a@example.com")
    async with get_engine().begin() as conn:
        await conn.execute(text("UPDATE users SET status = 'SUSPENDED'"))

    assert (await first.get("/api/v1/auth/me")).status_code == 403
    again = await client_factory().post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": PASSWORD}
    )
    assert again.status_code == 403


async def test_login_is_rate_limited_per_address(client: AsyncClient) -> None:
    codes = []
    for i in range(12):  # a different account each time, so only the per-address limit applies
        r = await client.post(
            "/api/v1/auth/login",
            json={"email": f"user{i}@example.com", "password": "whatever password"},
        )
        codes.append(r.status_code)
    assert codes[:10] == [401] * 10
    assert codes[10:] == [429, 429]
