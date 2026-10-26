from httpx import AsyncClient
from sqlalchemy import text

from app.db.session import get_engine
from tests.helpers import ClientFactory, Outbox, register, token_from, verify_email


async def _owner(
    make: ClientFactory, outbox: Outbox, email: str = "owner@example.com", org: str = "Alpha Salon"
) -> AsyncClient:
    c = make()
    await register(c, email, org)
    await verify_email(c, outbox, email)
    return c


async def _join(
    make: ClientFactory, outbox: Outbox, owner: AsyncClient, email: str, role: str
) -> AsyncClient:
    invite = await owner.post(
        "/api/v1/organizations/me/invitations", json={"email": email, "role": role}
    )
    assert invite.status_code == 201, invite.text
    member = make()
    await register(member, email)
    await verify_email(member, outbox, email)
    token = token_from(outbox, email, "invited")
    accepted = await member.post("/api/v1/invitations/accept", json={"token": token})
    assert accepted.status_code == 204, accepted.text
    return member


async def test_invited_user_joins_with_the_invited_role(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    staff = await _join(client_factory, outbox, owner, "staff@example.com", "receptionist")

    me = (await staff.get("/api/v1/auth/me")).json()
    assert [m["role"] for m in me["memberships"]] == ["receptionist"]
    members = {
        m["email"]: m["role"] for m in (await owner.get("/api/v1/organizations/me/members")).json()
    }
    assert members == {"owner@example.com": "owner", "staff@example.com": "receptionist"}


async def test_staff_can_read_but_not_write_or_invite(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.post("/api/v1/locations", json={"name": "Main", "timezone": "Asia/Kolkata"})
    staff = await _join(client_factory, outbox, owner, "staff@example.com", "receptionist")

    assert (await staff.get("/api/v1/locations")).status_code == 200
    assert (
        await staff.post("/api/v1/locations", json={"name": "X", "timezone": "UTC"})
    ).status_code == 403
    assert (
        await staff.patch("/api/v1/organizations/me", json={"name": "Mine now"})
    ).status_code == 403
    assert (await staff.get("/api/v1/organizations/me/members")).status_code == 403
    denied = await staff.post(
        "/api/v1/organizations/me/invitations",
        json={"email": "x@example.com", "role": "receptionist"},
    )
    assert denied.status_code == 403


async def test_branch_admin_can_view_team_and_invite(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    manager = await _join(client_factory, outbox, owner, "mgr@example.com", "branch_admin")
    assert (await manager.get("/api/v1/organizations/me/members")).status_code == 200
    invited = await manager.post(
        "/api/v1/organizations/me/invitations",
        json={"email": "x@example.com", "role": "receptionist"},
    )
    assert invited.status_code == 201
    assert (
        await manager.patch("/api/v1/organizations/me", json={"name": "Mine now"})
    ).status_code == 403


async def test_only_an_owner_can_invite_another_owner(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    admin = await _join(client_factory, outbox, owner, "admin@example.com", "clinic_admin")

    refused = await admin.post(
        "/api/v1/organizations/me/invitations", json={"email": "o2@example.com", "role": "owner"}
    )
    assert refused.status_code == 403
    allowed = await owner.post(
        "/api/v1/organizations/me/invitations", json={"email": "o2@example.com", "role": "owner"}
    )
    assert allowed.status_code == 201


async def test_unverified_inviter_is_blocked(client_factory: ClientFactory) -> None:
    c = client_factory()
    await register(c, "owner@example.com", "Alpha Salon")
    response = await c.post(
        "/api/v1/organizations/me/invitations",
        json={"email": "x@example.com", "role": "receptionist"},
    )
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "email_not_verified"


async def test_invitation_only_works_for_the_invited_email_and_once(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.post(
        "/api/v1/organizations/me/invitations",
        json={"email": "invitee@example.com", "role": "receptionist"},
    )
    token = token_from(outbox, "invitee@example.com", "invited")

    intruder = client_factory()
    await register(intruder, "intruder@example.com")
    await verify_email(intruder, outbox, "intruder@example.com")
    stolen = await intruder.post("/api/v1/invitations/accept", json={"token": token})
    assert stolen.status_code == 400
    assert (await intruder.get("/api/v1/auth/me")).json()["memberships"] == []

    invitee = client_factory()
    await register(invitee, "invitee@example.com")
    await verify_email(invitee, outbox, "invitee@example.com")
    assert (
        await invitee.post("/api/v1/invitations/accept", json={"token": token})
    ).status_code == 204
    assert (
        await invitee.post("/api/v1/invitations/accept", json={"token": token})
    ).status_code == 400


async def test_cannot_invite_an_existing_member(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    await _join(client_factory, outbox, owner, "staff@example.com", "receptionist")
    again = await owner.post(
        "/api/v1/organizations/me/invitations",
        json={"email": "staff@example.com", "role": "clinic_admin"},
    )
    assert again.status_code == 409


async def test_user_in_two_orgs_must_choose_one(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner_a = await _owner(client_factory, outbox, "a@example.com", "Alpha")
    owner_b = await _owner(client_factory, outbox, "b@example.com", "Beta")
    await owner_a.post(
        "/api/v1/organizations/me/invitations",
        json={"email": "b@example.com", "role": "receptionist"},
    )
    token = token_from(outbox, "b@example.com", "invited")
    assert (
        await owner_b.post("/api/v1/invitations/accept", json={"token": token})
    ).status_code == 204

    ambiguous = await owner_b.get("/api/v1/organizations/me")
    assert ambiguous.status_code == 400
    assert ambiguous.json()["error"]["code"] == "organization_required"

    memberships = (await owner_b.get("/api/v1/auth/me")).json()["memberships"]
    alpha = next(m for m in memberships if m["organization_name"] == "Alpha")
    chosen = await owner_b.get(
        "/api/v1/organizations/me", headers={"X-Organization-ID": alpha["organization_id"]}
    )
    assert chosen.json()["name"] == "Alpha"
    # Role is per organization: receptionist in Alpha cannot write there, but owns Beta.
    assert (
        await owner_b.patch(
            "/api/v1/organizations/me",
            json={"name": "x"},
            headers={"X-Organization-ID": alpha["organization_id"]},
        )
    ).status_code == 403


async def test_suspended_organization_is_locked_out(client_factory: ClientFactory) -> None:
    c = client_factory()
    await register(c, "a@example.com", "Alpha")
    async with get_engine().begin() as conn:
        await conn.execute(text("UPDATE organizations SET status = 'SUSPENDED'"))
    response = await c.get("/api/v1/organizations/me")
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "organization_suspended"


async def test_owner_can_update_organization_and_timezone_is_validated(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    ok = await owner.patch(
        "/api/v1/organizations/me", json={"name": "Alpha Studio", "timezone": "Asia/Kolkata"}
    )
    assert ok.status_code == 200
    assert ok.json()["timezone"] == "Asia/Kolkata"
    bad = await owner.patch("/api/v1/organizations/me", json={"timezone": "Nowhere/City"})
    assert bad.status_code == 422
