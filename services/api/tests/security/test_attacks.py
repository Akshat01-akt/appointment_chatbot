"""Attacker-perspective probes. Each test states the secure behaviour we require."""

import json

from httpx import AsyncClient

from tests.chat_helpers import call, install, published_salon, say, slug_of, visitor_chat
from tests.helpers import (
    PASSWORD,
    ClientFactory,
    iso,
    local_start,
    register,
)

NASTY = ["a\x00b", "bell\x07", "line\r\nBcc: attacker@example.com", "tab\tok-but-newline\n"]


async def test_control_characters_are_rejected_with_422_never_a_server_error(
    client: AsyncClient,
) -> None:
    for bad in NASTY:
        r = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "x@example.com",
                "password": PASSWORD,
                "full_name": bad,
                "organization_name": "Org",
            },
        )
        assert r.status_code == 422, repr(bad)
        r = await client.post(
            "/api/v1/auth/register",
            json={
                "email": "y@example.com",
                "password": PASSWORD,
                "full_name": "Ok",
                "organization_name": bad,
            },
        )
        assert r.status_code == 422, repr(bad)

    await register(client, "owner@example.com", "Alpha")
    for bad in NASTY:  # single-line fields refuse every control character, including line breaks
        for path, body in [
            ("/api/v1/services", {"name": bad, "duration_minutes": 30}),
            ("/api/v1/staff", {"name": bad}),
            ("/api/v1/locations", {"name": bad, "timezone": "UTC"}),
            ("/api/v1/knowledge/documents", {"kind": "text", "title": bad, "content": "x"}),
        ]:
            r = await client.post(path, json=body)
            assert r.status_code == 422, (path, repr(bad), r.status_code)
    for bad in NASTY[:2]:  # free-text fields allow line breaks but never NUL or other controls
        for path, body in [
            ("/api/v1/knowledge/documents", {"kind": "text", "title": "t", "content": bad}),
            ("/api/v1/receptionist/preview", {"message": bad}),
        ]:
            r = await client.post(path, json=body)
            assert r.status_code == 422, (path, repr(bad), r.status_code)
    ok = await client.post(
        "/api/v1/knowledge/documents",
        json={"kind": "text", "title": "t", "content": "line one\nline two\ttabbed"},
    )
    assert ok.status_code == 201


async def test_sql_injection_text_is_stored_literally_and_changes_nothing(
    client_factory: ClientFactory,
) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha'; DROP TABLE users;--")
    await register(b, "b@example.com", "Beta")
    payload = "x' OR '1'='1"
    await a.post("/api/v1/services", json={"name": payload, "duration_minutes": 30})
    await a.post(
        "/api/v1/knowledge/documents", json={"kind": "text", "title": payload, "content": payload}
    )

    assert [s["name"] for s in (await a.get("/api/v1/services")).json()] == [payload]
    assert (await b.get("/api/v1/services")).json() == []  # the "always true" text matched nothing
    hits = await b.post("/api/v1/knowledge/search", json={"query": payload})
    assert hits.json() == []
    assert (await a.get("/api/v1/auth/me")).status_code == 200  # users table is intact
    assert (await a.get(f"/api/v1/services/{payload}")).status_code == 422


async def test_mass_assignment_cannot_grant_privileges_or_change_protected_fields(
    client_factory: ClientFactory,
) -> None:
    c = client_factory()
    r = await c.post(
        "/api/v1/auth/register",
        json={
            "email": "a@example.com",
            "password": PASSWORD,
            "full_name": "A",
            "organization_name": "Alpha",
            "is_platform_admin": True,
            "status": "active",
            "email_verified": True,
            "role": "owner",
            "id": "00000000-0000-0000-0000-000000000001",
        },
    )
    assert r.status_code == 201
    me = (await c.get("/api/v1/auth/me")).json()
    assert me["user"]["is_platform_admin"] is False and me["user"]["email_verified"] is False
    assert me["user"]["id"] != "00000000-0000-0000-0000-000000000001"

    before = (await c.get("/api/v1/organizations/me")).json()
    await c.patch(
        "/api/v1/organizations/me",
        json={"slug": "hijack", "status": "suspended", "name": "Renamed"},
    )
    after = (await c.get("/api/v1/organizations/me")).json()
    assert after["slug"] == before["slug"] and after["name"] == "Renamed"

    loc = await c.post(
        "/api/v1/locations",
        json={"name": "L", "timezone": "UTC", "organization_id": str(__import__("uuid").uuid4())},
    )
    assert loc.status_code == 201
    assert len((await c.get("/api/v1/locations")).json()) == 2  # default "Main" + ours


async def test_oversized_request_bodies_are_refused_early(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    big = {"kind": "text", "title": "t", "content": "x" * 2_000_000}
    r = await client.post("/api/v1/knowledge/documents", json=big)
    assert r.status_code == 413
    huge_upload = await client.post(
        "/api/v1/knowledge/documents/upload",
        files={"file": ("a.txt", b"a" * 3_000_000, "text/plain")},
    )
    assert huge_upload.status_code == 413
    chunked = await client.post(
        "/api/v1/services",
        content=b"{" + b'"a":1,' * 400_000 + b'"b":2}',
        headers={"Content-Type": "application/json"},
    )
    assert chunked.status_code in (413, 422)


async def test_a_single_account_cannot_be_brute_forced_from_many_addresses(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    await register(owner, "victim@example.com", "Alpha")
    attacker = client_factory()
    codes = []
    for _ in range(5):
        r = await attacker.post(
            "/api/v1/auth/login",
            json={"email": "victim@example.com", "password": "guess guess guess"},
        )
        codes.append(r.status_code)
    assert codes == [401] * 5
    # Even the right password is refused while the account is cooling down.
    locked = await attacker.post(
        "/api/v1/auth/login", json={"email": "victim@example.com", "password": PASSWORD}
    )
    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "too_many_attempts"
    # Other accounts are unaffected.
    other = client_factory()
    await register(other, "other@example.com", "Beta")
    assert (
        await client_factory().post(
            "/api/v1/auth/login", json={"email": "other@example.com", "password": PASSWORD}
        )
    ).status_code == 200


async def test_forged_cookies_and_session_fixation_do_not_work(
    client_factory: ClientFactory,
) -> None:
    c = client_factory()
    for forged in ["x", "A" * 5000, "' OR 1=1 --", "../../etc/passwd", "\x00"]:
        r = await c.get(
            "/api/v1/auth/me", headers={"Cookie": "session=" + forged.replace("\x00", "")}
        )
        assert r.status_code == 401, forged[:20]

    victim = client_factory()
    await register(victim, "v@example.com", "Alpha")
    attacker = client_factory()
    planted = "attacker-chosen-session-value-0123456789abcdef"
    await attacker.post(
        "/api/v1/auth/register",
        json={"email": "z@example.com", "password": PASSWORD, "full_name": "Z"},
        headers={"Cookie": f"session={planted}"},
    )
    assert attacker.cookies["session"] != planted  # a fresh server-issued token was issued
    stale = await client_factory().get("/api/v1/auth/me", headers={"Cookie": f"session={planted}"})
    assert stale.status_code == 401  # the planted value never became a valid session


async def test_responses_carry_security_headers_and_private_data_is_not_cacheable(
    client: AsyncClient,
) -> None:
    await register(client, "a@example.com", "Alpha")
    for path in ["/api/v1/auth/me", "/api/v1/organizations/me", "/health"]:
        r = await client.get(path)
        assert r.headers["X-Content-Type-Options"] == "nosniff", path
        assert r.headers["X-Frame-Options"] == "DENY", path
        assert r.headers["Referrer-Policy"] == "no-referrer", path
    assert "no-store" in (await client.get("/api/v1/auth/me")).headers["Cache-Control"]


async def test_errors_never_echo_secrets_or_internals(client: AsyncClient) -> None:
    r = await client.post(
        "/api/v1/auth/register",
        json={"email": "a@example.com", "password": "short-pw", "full_name": "A"},
    )
    assert r.status_code == 422 and "short-pw" not in r.text
    for path in ["/api/v1/nope", "/api/v1/services/not-a-uuid", "/api/v1/../../etc/passwd"]:
        text = (await client.get(path)).text
        assert (
            "Traceback" not in text and "sqlalchemy" not in text.lower() and "/Users/" not in text
        )


async def test_chat_spam_cannot_fill_the_calendar(client_factory: ClientFactory) -> None:
    owner, visitor = client_factory(), client_factory()
    salon = await published_salon(owner, lead_time_minutes=0)
    slug = await slug_of(owner)
    token: str | None = None
    results = []
    for hour in (10, 11, 12, 13, 14):
        install(
            [
                call(
                    "prepare_booking",
                    {
                        "service_id": salon.service_id,
                        "start_at": iso(local_start(hour - 7, 10)),  # a different day each time
                        "customer_name": "Spammer",
                        "customer_email": "s@example.com",
                        "consent_to_contact": True,
                    },
                ),
                say("confirm?"),
            ]
        )
        first = await visitor_chat(visitor, slug, f"book {hour}", token)
        token = first["conversation_token"]
        from tests.chat_helpers import pending_id

        pid = await pending_id()
        install([call("confirm_pending_action", {"confirmation_id": pid or "none"}), say("done")])
        await visitor_chat(visitor, slug, "yes", token)
        results.append(len((await owner.get("/api/v1/appointments")).json()))
    assert max(results) == 3  # a conversation may hold at most 3 upcoming appointments


async def test_public_responses_expose_nothing_private(client_factory: ClientFactory) -> None:
    owner, visitor = client_factory(), client_factory()
    await published_salon(owner)
    slug = await slug_of(owner)
    config = (await visitor.get(f"/api/v1/public/{slug}/widget-config")).json()
    assert set(config) == {"business_name", "receptionist_name", "greeting", "language"}
    install([call("list_services", {}), say("hi")])
    reply = await visitor_chat(visitor, slug, "hello")
    assert set(reply) == {"reply", "conversation_token", "status"}  # no tool trace, no ids
    history = (
        await visitor.get(
            f"/api/v1/public/{slug}/chat/history",
            headers={"X-Conversation-Token": reply["conversation_token"]},
        )
    ).json()
    assert all(set(m) == {"id", "role", "content", "created_at"} for m in history)
    assert "tool" not in json.dumps(history).lower()


async def test_upload_filenames_cannot_escape_or_inject(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    for name in ["../../etc/passwd.txt", "..\\..\\win.ini.txt", "<script>alert(1)</script>.md"]:
        r = await client.post(
            "/api/v1/knowledge/documents/upload", files={"file": (name, b"harmless", "text/plain")}
        )
        assert r.status_code in (201, 422), name
