from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import text

from app.db.session import get_engine
from tests.helpers import PASSWORD, ClientFactory, Outbox, code_from, register, verify_email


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


async def test_verify_email_with_the_emailed_code_is_single_use(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "a@example.com")
    code = code_from(outbox, "a@example.com", "Verify")
    body = {"email": "a@example.com", "code": code}

    first = await client.post("/api/v1/auth/verify-email", json=body)
    second = await client.post("/api/v1/auth/verify-email", json=body)
    assert first.status_code == 204
    assert second.status_code == 400
    assert (await client.get("/api/v1/auth/me")).json()["user"]["email_verified"] is True


async def test_wrong_malformed_and_expired_codes_are_rejected(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "a@example.com")
    code = code_from(outbox, "a@example.com", "Verify")
    wrong = "000000" if code != "000000" else "111111"
    bad = await client.post(
        "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": wrong}
    )
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "invalid_code"
    for junk in ("12345", "1234567", "abcdef", "12 456"):
        r = await client.post(
            "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": junk}
        )
        assert r.status_code == 422, junk
    unknown = await client.post(
        "/api/v1/auth/verify-email", json={"email": "nobody@example.com", "code": code}
    )
    assert unknown.status_code == 400 and unknown.json()["error"]["code"] == "invalid_code"

    async with get_engine().begin() as conn:
        await conn.execute(
            text("UPDATE email_tokens SET expires_at = :t"),
            {"t": datetime.now(UTC) - timedelta(minutes=1)},
        )
    expired = await client.post(
        "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": code}
    )
    assert expired.status_code == 400


async def test_five_wrong_tries_lock_that_code_even_for_the_right_answer(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "a@example.com")
    code = code_from(outbox, "a@example.com", "Verify")
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        r = await client.post(
            "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": wrong}
        )
        assert r.status_code == 400
    locked = await client.post(
        "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": code}
    )
    assert locked.status_code == 429 and locked.json()["error"]["code"] == "too_many_attempts"
    # asking for a fresh code is the way out
    assert (await client.post("/api/v1/auth/resend-verification")).status_code == 204
    fresh = code_from(outbox, "a@example.com", "Verify")
    ok = await client.post(
        "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": fresh}
    )
    assert ok.status_code == 204


async def test_a_new_code_replaces_the_old_one(client: AsyncClient, outbox: Outbox) -> None:
    await register(client, "a@example.com")
    old = code_from(outbox, "a@example.com", "Verify")
    assert (await client.post("/api/v1/auth/resend-verification")).status_code == 204
    new = code_from(outbox, "a@example.com", "Verify")
    if new != old:  # one in a million the two codes match
        stale = await client.post(
            "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": old}
        )
        assert stale.status_code == 400
    fresh = await client.post(
        "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": new}
    )
    assert fresh.status_code == 204


async def test_a_code_only_works_for_the_email_it_was_sent_to(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com")
    await register(b, "b@example.com")
    a_code = code_from(outbox, "a@example.com", "Verify")
    b_code = code_from(outbox, "b@example.com", "Verify")
    if a_code != b_code:
        r = await b.post(
            "/api/v1/auth/verify-email", json={"email": "b@example.com", "code": a_code}
        )
        assert r.status_code == 400
        assert (await b.get("/api/v1/auth/me")).json()["user"]["email_verified"] is False


async def test_codes_are_stored_only_as_hashes(client: AsyncClient, outbox: Outbox) -> None:
    await register(client, "a@example.com")
    code = code_from(outbox, "a@example.com", "Verify")
    async with get_engine().begin() as conn:
        stored = (await conn.execute(text("SELECT token_hash FROM email_tokens"))).scalars().all()
    assert stored and all(code not in value and len(value) == 64 for value in stored)


async def test_the_sign_up_email_carries_a_code_not_a_link(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "a@example.com", "Alpha Salon")
    mail = next(m for m in outbox if m.to == "a@example.com")
    assert "Alpha Salon" in mail.subject and "Alpha Salon" in mail.body
    assert "Welcome to Alpha Salon" in mail.body
    assert "token=" not in mail.body and "http" not in mail.body
    assert mail.html and "Alpha Salon" in mail.html
    assert (
        mail.organization_id is not None
    )  # so the clinic's own mail account is used when it has one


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
    assert "token=" not in outbox[0].body
    assert code_from(outbox, "a@example.com", "Reset") in outbox[0].body


async def test_reset_password_with_the_code_changes_password_and_ends_all_sessions(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    session_a = client_factory()
    await register(session_a, "a@example.com")
    await session_a.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    code = code_from(outbox, "a@example.com", "Reset")

    other = client_factory()
    new_password = "a brand new passphrase"
    body = {"email": "a@example.com", "code": code, "new_password": new_password}
    assert (await other.post("/api/v1/auth/reset-password", json=body)).status_code == 204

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
        "/api/v1/auth/reset-password", json={**body, "new_password": "yet another passphrase"}
    )
    assert reuse.status_code == 400


async def test_wrong_reset_codes_are_counted_and_lock_the_code(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "a@example.com")
    await client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    code = code_from(outbox, "a@example.com", "Reset")
    wrong = "000000" if code != "000000" else "111111"
    body = {"email": "a@example.com", "new_password": "a brand new passphrase"}
    for _ in range(5):
        assert (
            await client.post("/api/v1/auth/reset-password", json={**body, "code": wrong})
        ).status_code == 400
    locked = await client.post("/api/v1/auth/reset-password", json={**body, "code": code})
    assert locked.status_code == 429
    login = await client.post(
        "/api/v1/auth/login", json={"email": "a@example.com", "password": PASSWORD}
    )
    assert login.status_code == 200  # the password was not changed


async def test_a_verification_code_cannot_reset_a_password_and_the_reverse(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "a@example.com")
    verify_code = code_from(outbox, "a@example.com", "Verify")
    await client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    reset_code = code_from(outbox, "a@example.com", "Reset")
    if verify_code != reset_code:
        cross = await client.post(
            "/api/v1/auth/reset-password",
            json={
                "email": "a@example.com",
                "code": verify_code,
                "new_password": "a brand new passphrase",
            },
        )
        assert cross.status_code == 400
        cross2 = await client.post(
            "/api/v1/auth/verify-email", json={"email": "a@example.com", "code": reset_code}
        )
        assert cross2.status_code == 400


async def test_reset_email_uses_the_clinics_own_template_and_branding(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "a@example.com", "Alpha Salon")
    await verify_email(client, outbox, "a@example.com")
    base = "/api/v1/organizations/me"
    await client.put(
        f"{base}/email-branding",
        json={
            "clinic_name": "Bright Smile",
            "sender_name": "Bright Team",
            "clinic_phone": "555 0100",
        },
    )
    custom = {
        "subject": "Code for {{user_name}} at {{clinic_name}}",
        "body": "Use {{otp_code}} within {{expiry_minutes}} min.\nCall {{clinic_phone}}",
    }
    assert (
        await client.put(f"{base}/email-templates/forgot_password", json=custom)
    ).status_code == 200
    outbox.clear()
    await client.post("/api/v1/auth/forgot-password", json={"email": "a@example.com"})
    mail = outbox[0]
    assert mail.subject == "Code for Test User at Bright Smile"
    assert mail.body.startswith("Use ") and "Call 555 0100" in mail.body
    assert mail.from_name == "Bright Team"
    assert code_from(outbox, "a@example.com", "Code for") in mail.body


async def test_a_user_without_a_clinic_gets_the_platform_default_wording(
    client: AsyncClient, outbox: Outbox
) -> None:
    await register(client, "solo@example.com")  # no organization yet
    mail = next(m for m in outbox if m.to == "solo@example.com")
    assert "AI Receptionist" in mail.subject and mail.organization_id is None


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
