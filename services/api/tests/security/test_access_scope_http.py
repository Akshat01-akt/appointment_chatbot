"""Attacker view of clinic roles: a member must only reach the doctors and branches they were given."""

from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Any

from httpx import AsyncClient

from tests.helpers import EVERY_DAY_9_TO_17, ClientFactory, Outbox, iso
from tests.security.test_rbac_and_invitations import _join, _owner

API = "/api/v1"


def utc_day(days_ahead: int) -> str:
    return (datetime.now(UTC).date() + timedelta(days=days_ahead)).isoformat()


def utc_start(days_ahead: int, hour: int) -> datetime:
    """The clinic runs on UTC in these tests, so its 9-17 hours are 9-17 UTC."""
    day = datetime.now(UTC).date() + timedelta(days=days_ahead)
    return datetime.combine(day, time(hour), tzinfo=UTC)


@dataclass
class Clinic:
    owner: AsyncClient
    main: str
    second: str
    service: str
    doc: dict[str, str]  # "a", "b" work at Main; "c" works at the second branch
    appt: dict[str, str]  # one confirmed appointment per doctor
    user: dict[str, str]  # email -> user id
    make: ClientFactory
    outbox: Outbox

    async def member(self, role: str, name: str) -> AsyncClient:
        client = await _join(self.make, self.outbox, self.owner, f"{name}@example.com", role)
        members = (await self.owner.get(f"{API}/organizations/me/members")).json()
        self.user[name] = next(m["user_id"] for m in members if m["email"] == f"{name}@example.com")
        return client

    async def set_access(self, name: str, **body: Any) -> Any:
        r = await self.owner.put(
            f"{API}/organizations/me/members/{self.user[name]}/access", json=body
        )
        assert r.status_code == 200, r.text
        return r.json()


async def _clinic(make: ClientFactory, outbox: Outbox) -> Clinic:
    owner = await _owner(make, outbox)
    service = (
        await owner.post(f"{API}/services", json={"name": "Consult", "duration_minutes": 30})
    ).json()["id"]
    main = (await owner.get(f"{API}/locations")).json()[0]["id"]
    doc: dict[str, str] = {}
    for key in ("a", "b"):  # created while there is one branch, so they work at Main
        r = await owner.post(f"{API}/staff", json={"name": f"Dr {key}", "service_ids": [service]})
        doc[key] = r.json()["id"]
    second = (
        await owner.post(f"{API}/locations", json={"name": "Second", "timezone": "Asia/Kolkata"})
    ).json()["id"]
    r = await owner.post(f"{API}/staff", json={"name": "Dr c", "service_ids": [service]})
    doc["c"] = r.json()["id"]
    assert (
        await owner.put(f"{API}/staff/{doc['c']}/locations", json={"location_ids": [second]})
    ).status_code == 200
    for key, place in (("a", main), ("b", main), ("c", second)):
        rules = [{**r, "location_id": place} for r in EVERY_DAY_9_TO_17]
        r = await owner.put(f"{API}/staff/{doc[key]}/availability", json={"rules": rules})
        assert r.status_code == 200, r.text
    appt: dict[str, str] = {}
    for key in doc:
        r = await owner.post(
            f"{API}/appointments",
            json={
                "service_id": service,
                "staff_id": doc[key],
                "start_at": iso(utc_start(3, 10)),
                "customer": {"name": f"Patient {key}", "consent": True},
            },
        )
        assert r.status_code == 201, r.text
        appt[key] = r.json()["id"]
    return Clinic(owner, main, second, service, doc, appt, {}, make, outbox)


async def _ids(client: AsyncClient, path: str) -> set[str]:
    r = await client.get(f"{API}{path}")
    assert r.status_code == 200, r.text
    return {row["id"] for row in r.json()}


# ----------------------------------------------------------------------------- branch admin
async def test_branch_admin_only_reaches_their_branch(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    admin = await c.member("branch_admin", "ba")
    await c.set_access("ba", location_ids=[c.main])

    assert await _ids(admin, "/staff") == {c.doc["a"], c.doc["b"]}
    assert await _ids(admin, "/locations") == {c.main}
    assert await _ids(admin, "/appointments") == {c.appt["a"], c.appt["b"]}

    assert (await admin.get(f"{API}/staff/{c.doc['c']}")).status_code == 404
    assert (await admin.patch(f"{API}/staff/{c.doc['c']}", json={"name": "X"})).status_code == 404
    assert (await admin.delete(f"{API}/staff/{c.doc['c']}")).status_code == 404
    assert (await admin.get(f"{API}/staff/{c.doc['c']}/availability")).status_code == 404
    r = await admin.put(f"{API}/staff/{c.doc['c']}/availability", json={"rules": []})
    assert r.status_code == 404
    r = await admin.post(
        f"{API}/staff/{c.doc['c']}/exceptions",
        json={"starts_at": iso(utc_start(5, 9)), "ends_at": iso(utc_start(5, 12))},
    )
    assert r.status_code == 404
    assert (await admin.get(f"{API}/appointments/{c.appt['c']}")).status_code == 404
    r = await admin.post(f"{API}/appointments/{c.appt['c']}/cancel", json={})
    assert r.status_code == 404
    assert (await c.owner.get(f"{API}/appointments/{c.appt['c']}")).json()["status"] == "confirmed"


async def test_branch_admin_cannot_book_or_move_outside_their_branch(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    admin = await c.member("branch_admin", "ba")
    await c.set_access("ba", location_ids=[c.main])
    booking = {
        "service_id": c.service,
        "start_at": iso(utc_start(4, 11)),
        "customer": {"name": "P", "consent": True},
    }
    r = await admin.post(f"{API}/appointments", json={**booking, "staff_id": c.doc["c"]})
    assert r.status_code == 403
    r = await admin.post(f"{API}/appointments", json={**booking, "staff_id": c.doc["a"]})
    assert r.status_code == 201
    moved = await admin.post(
        f"{API}/appointments/{c.appt['a']}/reschedule",
        json={"start_at": iso(utc_start(4, 12)), "staff_id": c.doc["c"]},
    )
    assert moved.status_code == 403
    # Unassigned bookings are only ever given to someone the caller may use.
    r = await admin.post(f"{API}/appointments", json={**booking, "start_at": iso(utc_start(4, 14))})
    assert r.status_code == 201 and r.json()["location_id"] == c.main


async def test_branch_admin_creates_staff_into_their_own_branches_only(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    admin = await c.member("branch_admin", "ba")
    r = await admin.post(f"{API}/staff", json={"name": "New", "service_ids": []})
    assert r.status_code == 403  # no branch assigned yet
    await c.set_access("ba", location_ids=[c.second])
    r = await admin.post(f"{API}/staff", json={"name": "New", "service_ids": []})
    assert r.status_code == 201
    new = r.json()["id"]
    assert (await admin.get(f"{API}/staff/{new}/locations")).json()["location_ids"] == [c.second]
    # Cannot pull a doctor of another branch in, or push one out of a branch they do not run.
    r = await admin.put(f"{API}/staff/{c.doc['a']}/locations", json={"location_ids": [c.second]})
    assert r.status_code == 404  # Dr a is not at the second branch: invisible
    r = await admin.put(f"{API}/staff/{c.doc['c']}/locations", json={"location_ids": [c.main]})
    assert r.status_code == 403  # adding Main would reach beyond their branch


async def test_branch_admin_hours_edit_keeps_other_branch_hours(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    await c.owner.put(
        f"{API}/staff/{c.doc['a']}/locations", json={"location_ids": [c.main, c.second]}
    )
    rules = [
        {"weekday": 0, "start_time": "09:00:00", "end_time": "12:00:00", "location_id": c.main},
        {"weekday": 1, "start_time": "09:00:00", "end_time": "12:00:00", "location_id": c.second},
    ]
    assert (
        await c.owner.put(f"{API}/staff/{c.doc['a']}/availability", json={"rules": rules})
    ).status_code == 200
    admin = await c.member("branch_admin", "ba")
    await c.set_access("ba", location_ids=[c.main])

    seen = (await admin.get(f"{API}/staff/{c.doc['a']}/availability")).json()["rules"]
    assert {r["location_id"] for r in seen} == {c.main}
    outside = [{**rules[1]}]
    assert (
        await admin.put(f"{API}/staff/{c.doc['a']}/availability", json={"rules": outside})
    ).status_code == 403
    mine = [{**rules[0], "end_time": "13:00:00"}]
    assert (
        await admin.put(f"{API}/staff/{c.doc['a']}/availability", json={"rules": mine})
    ).status_code == 200
    stored = (await c.owner.get(f"{API}/staff/{c.doc['a']}/availability")).json()["rules"]
    assert {(r["location_id"], r["end_time"]) for r in stored} == {
        (c.main, "13:00:00"),
        (c.second, "12:00:00"),
    }


# ------------------------------------------------------------------------------ receptionist
async def test_receptionist_only_reaches_granted_doctors_at_their_branches(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    rec = await c.member("receptionist", "rec")
    assert await _ids(rec, "/appointments") == set()  # nothing is granted yet
    assert await _ids(rec, "/staff") == set()

    await c.set_access("rec", grant_staff_ids=[c.doc["a"], c.doc["c"]], location_ids=[c.main])
    assert await _ids(rec, "/staff") == {c.doc["a"]}  # Dr c is granted but at another branch
    assert await _ids(rec, "/appointments") == {c.appt["a"]}
    assert await _ids(rec, "/locations") == {c.main}
    assert (await rec.get(f"{API}/appointments/{c.appt['b']}")).status_code == 404
    assert (await rec.post(f"{API}/appointments/{c.appt['b']}/cancel", json={})).status_code == 404
    assert (await rec.post(f"{API}/appointments/{c.appt['c']}/cancel", json={})).status_code == 404

    moved = await rec.post(
        f"{API}/appointments/{c.appt['a']}/reschedule",
        json={"start_at": iso(utc_start(3, 11)), "staff_id": c.doc["b"]},
    )
    assert moved.status_code == 403
    slots = await rec.get(
        f"{API}/availability", params={"service_id": c.service, "date": utc_day(3)}
    )
    assert {s["staff_id"] for s in slots.json()} == {c.doc["a"]}
    assert (await rec.post(f"{API}/appointments/{c.appt['a']}/cancel", json={})).status_code == 200


async def test_receptionist_cannot_change_staff_or_manage_access(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    rec = await c.member("receptionist", "rec")
    await c.set_access("rec", grant_staff_ids=[c.doc["a"]], location_ids=[c.main])
    assert (await rec.patch(f"{API}/staff/{c.doc['a']}", json={"name": "X"})).status_code == 403
    r = await rec.put(f"{API}/staff/{c.doc['a']}/availability", json={"rules": []})
    assert r.status_code == 403
    mine = f"{API}/organizations/me/members/{c.user['rec']}"
    assert (
        await rec.put(f"{mine}/access", json={"grant_staff_ids": [c.doc["b"]]})
    ).status_code == 403
    assert (await rec.put(f"{mine}/role", json={"role": "owner"})).status_code == 403


# ---------------------------------------------------------------------------------- doctor
async def test_doctor_reaches_only_their_own_calendar_and_hours(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    doctor = await c.member("doctor", "dr")
    assert await _ids(doctor, "/appointments") == set()  # not linked to a doctor profile yet
    await c.set_access("dr", staff_id=c.doc["b"])

    assert await _ids(doctor, "/appointments") == {c.appt["b"]}
    assert await _ids(doctor, "/staff") == {c.doc["b"]}
    assert (
        await doctor.post(f"{API}/appointments/{c.appt['b']}/cancel", json={})
    ).status_code == 200
    assert (
        await doctor.post(f"{API}/appointments/{c.appt['a']}/cancel", json={})
    ).status_code == 404

    own = [{"weekday": 0, "start_time": "10:00:00", "end_time": "12:00:00", "location_id": c.main}]
    assert (
        await doctor.put(f"{API}/staff/{c.doc['b']}/availability", json={"rules": own})
    ).status_code == 200
    block = {"starts_at": iso(utc_start(6, 9)), "ends_at": iso(utc_start(6, 12))}
    r = await doctor.post(f"{API}/staff/{c.doc['b']}/exceptions", json=block)
    assert r.status_code == 201
    r = await doctor.delete(f"{API}/staff/{c.doc['b']}/exceptions/{r.json()['id']}")
    assert r.status_code == 204

    # Not their record, not their profile, not other doctors' hours.
    assert (
        await doctor.put(f"{API}/staff/{c.doc['a']}/availability", json={"rules": []})
    ).status_code == 404
    assert (await doctor.patch(f"{API}/staff/{c.doc['b']}", json={"name": "X"})).status_code == 403
    assert (
        await doctor.post(f"{API}/staff", json={"name": "X", "service_ids": []})
    ).status_code == 403
    assert (
        await doctor.put(f"{API}/staff/{c.doc['b']}/locations", json={"location_ids": []})
    ).status_code == 403


# -------------------------------------------------------------------- managing access (owner side)
async def test_access_is_visible_in_the_member_list_and_replaced_wholesale(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    await c.member("receptionist", "rec")
    body = await c.set_access(
        "rec", grant_staff_ids=[c.doc["a"], c.doc["b"]], location_ids=[c.main]
    )
    assert body["role"] == "receptionist" and body["staff_id"] is None
    assert set(body["grant_staff_ids"]) == {c.doc["a"], c.doc["b"]}
    assert body["location_ids"] == [c.main]
    again = await c.set_access("rec", grant_staff_ids=[c.doc["a"]], location_ids=[])
    assert again["grant_staff_ids"] == [c.doc["a"]] and again["location_ids"] == []
    listed = {m["email"]: m for m in (await c.owner.get(f"{API}/organizations/me/members")).json()}
    assert listed["rec@example.com"]["grant_staff_ids"] == [c.doc["a"]]
    assert listed["owner@example.com"]["grant_staff_ids"] == []


async def test_doctor_link_must_be_unique_and_real(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    await c.member("doctor", "d1")
    await c.member("doctor", "d2")
    await c.set_access("d1", staff_id=c.doc["a"])
    r = await c.owner.put(
        f"{API}/organizations/me/members/{c.user['d2']}/access", json={"staff_id": c.doc["a"]}
    )
    assert r.status_code == 409
    r = await c.owner.put(
        f"{API}/organizations/me/members/{c.user['d2']}/access",
        json={"staff_id": "00000000-0000-0000-0000-000000000001"},
    )
    assert r.status_code == 422
    r = await c.owner.put(
        f"{API}/organizations/me/members/{c.user['d2']}/access",
        json={"location_ids": ["00000000-0000-0000-0000-000000000001"]},
    )
    assert r.status_code == 422


async def test_access_cannot_cross_organizations(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    rival = await _owner(client_factory, outbox, "rival@example.com", "Rival Clinic")
    other_staff = (
        await rival.post(f"{API}/staff", json={"name": "Theirs", "service_ids": []})
    ).json()["id"]
    rival_user = next(
        m["user_id"] for m in (await rival.get(f"{API}/organizations/me/members")).json()
    )
    await c.member("receptionist", "rec")
    mine = f"{API}/organizations/me/members/{c.user['rec']}"
    assert (
        await c.owner.put(f"{mine}/access", json={"grant_staff_ids": [other_staff]})
    ).status_code == 422
    # Their member is not ours to edit, and we learn nothing about them.
    r = await c.owner.put(
        f"{API}/organizations/me/members/{rival_user}/access", json={"grant_staff_ids": []}
    )
    assert r.status_code == 404
    r = await c.owner.put(
        f"{API}/organizations/me/members/{rival_user}/role", json={"role": "doctor"}
    )
    assert r.status_code == 404


async def test_changing_a_role_clears_the_old_access(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    await c.member("receptionist", "rec")
    await c.set_access("rec", grant_staff_ids=[c.doc["a"]], location_ids=[c.main])
    r = await c.owner.put(
        f"{API}/organizations/me/members/{c.user['rec']}/role", json={"role": "doctor"}
    )
    assert r.status_code == 200 and r.json()["role"] == "doctor"
    assert r.json()["grant_staff_ids"] == [] and r.json()["location_ids"] == []
    assert r.json()["staff_id"] is None


# ----------------------------------------------------------------------- no privilege escalation
async def test_branch_admin_cannot_escalate(client_factory: ClientFactory, outbox: Outbox) -> None:
    c = await _clinic(client_factory, outbox)
    admin = await c.member("branch_admin", "ba")
    await c.set_access("ba", location_ids=[c.main])
    await c.member("receptionist", "rec")
    await c.member("branch_admin", "ba2")
    admin_path = f"{API}/organizations/me/members"

    for role in ("owner", "clinic_admin", "branch_admin"):  # invite or promote to power
        r = await admin.post(
            f"{API}/organizations/me/invitations",
            json={"email": f"{role}@example.com", "role": role},
        )
        assert r.status_code == 403, role
        r = await admin.put(f"{admin_path}/{c.user['rec']}/role", json={"role": role})
        assert r.status_code == 403, role
    ok = await admin.put(f"{admin_path}/{c.user['rec']}/role", json={"role": "doctor"})
    assert ok.status_code == 200

    # Peers and superiors are out of reach, and so is oneself.
    owner_id = next(
        m["user_id"] for m in (await c.owner.get(f"{admin_path}")).json() if m["role"] == "owner"
    )
    for target in (owner_id, c.user["ba2"], c.user["ba"]):
        assert (
            await admin.put(f"{admin_path}/{target}/access", json={"location_ids": [c.main]})
        ).status_code == 403
        assert (
            await admin.put(f"{admin_path}/{target}/role", json={"role": "doctor"})
        ).status_code == 403

    # Within their own branch they can hand out access; beyond it they cannot.
    r = await admin.put(
        f"{admin_path}/{c.user['rec']}/access",
        json={"grant_staff_ids": [c.doc["a"]], "location_ids": [c.main]},
    )
    assert r.status_code == 200
    r = await admin.put(
        f"{admin_path}/{c.user['rec']}/access",
        json={"grant_staff_ids": [c.doc["a"]], "location_ids": [c.main, c.second]},
    )
    assert r.status_code == 403
    r = await admin.put(
        f"{admin_path}/{c.user['rec']}/access",
        json={"grant_staff_ids": [c.doc["a"], c.doc["c"]], "location_ids": [c.main]},
    )
    assert r.status_code == 403


async def test_clinic_admin_cannot_touch_or_create_owners(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    c = await _clinic(client_factory, outbox)
    admin = await c.member("clinic_admin", "ca")
    owner_id = next(
        m["user_id"]
        for m in (await c.owner.get(f"{API}/organizations/me/members")).json()
        if m["role"] == "owner"
    )
    base = f"{API}/organizations/me/members"
    assert (await admin.put(f"{base}/{owner_id}/role", json={"role": "doctor"})).status_code == 403
    assert (await admin.put(f"{base}/{owner_id}/access", json={})).status_code == 403
    await c.member("receptionist", "rec")
    assert (
        await admin.put(f"{base}/{c.user['rec']}/role", json={"role": "owner"})
    ).status_code == 403
    assert (
        await admin.put(f"{base}/{c.user['ca']}/role", json={"role": "owner"})
    ).status_code == 403
    assert (
        await admin.put(f"{base}/{c.user['rec']}/role", json={"role": "branch_admin"})
    ).status_code == 200
