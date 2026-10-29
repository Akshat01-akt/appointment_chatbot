from typing import Any

from httpx import AsyncClient

from tests.helpers import (
    EVERY_DAY_9_TO_17,
    ClientFactory,
    Outbox,
    local_start,
    make_salon,
    register,
    verify_email,
)


async def test_service_crud_and_validation(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    created = await client.post(
        "/api/v1/services",
        json={
            "name": "Colour",
            "duration_minutes": 90,
            "price_minor": 280000,
            "buffer_after_minutes": 15,
        },
    )
    assert created.status_code == 201
    service = created.json()
    assert service["currency"] == "INR" and service["is_active"] is True

    patched = await client.patch(
        f"/api/v1/services/{service['id']}", json={"price_minor": 300000, "is_active": False}
    )
    assert patched.json()["price_minor"] == 300000
    assert patched.json()["is_active"] is False
    assert [s["id"] for s in (await client.get("/api/v1/services")).json()] == [service["id"]]

    invalid: list[dict[str, Any]] = [
        {"duration_minutes": 0},
        {"duration_minutes": 30, "price_minor": -1},
        {"name": ""},
    ]
    for bad in invalid:
        r = await client.post("/api/v1/services", json={"name": "X", "duration_minutes": 30, **bad})
        assert r.status_code == 422, bad

    assert (await client.delete(f"/api/v1/services/{service['id']}")).status_code == 204
    assert (await client.get(f"/api/v1/services/{service['id']}")).status_code == 404


async def test_service_with_appointments_cannot_be_deleted(client: AsyncClient) -> None:
    salon = await make_salon(client)
    booked = await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 10)))
    assert booked.status_code == 201
    r = await client.delete(f"/api/v1/services/{salon.service_id}")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "service_in_use"


async def test_staff_services_weekly_hours_and_time_off(client: AsyncClient) -> None:
    salon = await make_salon(client)
    other = (
        await client.post("/api/v1/services", json={"name": "Beard trim", "duration_minutes": 20})
    ).json()["id"]

    updated = await client.patch(
        f"/api/v1/staff/{salon.staff_id}",
        json={"title": "Senior stylist", "service_ids": [salon.service_id, other]},
    )
    assert updated.status_code == 200
    assert set(updated.json()["service_ids"]) == {salon.service_id, other}

    unknown = await client.patch(
        f"/api/v1/staff/{salon.staff_id}",
        json={"service_ids": ["00000000-0000-0000-0000-000000000001"]},
    )
    assert unknown.status_code == 422

    hours = (await client.get(f"/api/v1/staff/{salon.staff_id}/availability")).json()["rules"]
    assert len(hours) == len(EVERY_DAY_9_TO_17)

    overlapping = await client.put(
        f"/api/v1/staff/{salon.staff_id}/availability",
        json={
            "rules": [
                {"weekday": 0, "start_time": "09:00:00", "end_time": "13:00:00"},
                {"weekday": 0, "start_time": "12:00:00", "end_time": "15:00:00"},
            ]
        },
    )
    assert overlapping.status_code == 422
    backwards = await client.put(
        f"/api/v1/staff/{salon.staff_id}/availability",
        json={"rules": [{"weekday": 0, "start_time": "13:00:00", "end_time": "09:00:00"}]},
    )
    assert backwards.status_code == 422

    leave = await client.post(
        f"/api/v1/staff/{salon.staff_id}/exceptions",
        json={
            "starts_at": local_start(5, 0).isoformat(),
            "ends_at": local_start(6, 0).isoformat(),
            "reason": "Holiday",
        },
    )
    assert leave.status_code == 201
    listed = (await client.get(f"/api/v1/staff/{salon.staff_id}/exceptions")).json()
    assert [e["reason"] for e in listed] == ["Holiday"]
    assert (
        await client.delete(f"/api/v1/staff/{salon.staff_id}/exceptions/{leave.json()['id']}")
    ).status_code == 204
    assert (await client.get(f"/api/v1/staff/{salon.staff_id}/exceptions")).json() == []

    naive = await client.post(
        f"/api/v1/staff/{salon.staff_id}/exceptions",
        json={"starts_at": "2030-01-01T09:00:00", "ends_at": "2030-01-01T10:00:00"},
    )
    assert naive.status_code == 422  # timestamps must carry a timezone


async def test_staff_in_use_cannot_be_deleted_but_unused_can(client: AsyncClient) -> None:
    salon = await make_salon(client)
    spare = (await client.post("/api/v1/staff", json={"name": "Spare"})).json()["id"]
    assert (await client.delete(f"/api/v1/staff/{spare}")).status_code == 204

    await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 10)))
    r = await client.delete(f"/api/v1/staff/{salon.staff_id}")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "staff_in_use"


async def test_roles_can_read_but_only_admins_change_services_and_staff(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = client_factory()
    salon = await make_salon(owner)
    await verify_email(owner, outbox, "owner@example.com")

    async def join(email: str, role: str) -> AsyncClient:
        await owner.post(
            "/api/v1/organizations/me/invitations", json={"email": email, "role": role}
        )
        member = client_factory()
        await register(member, email)
        await verify_email(member, outbox, email)
        token = [m for m in outbox if m.to == email and "invited" in m.subject][-1].body.split(
            "token="
        )[1]
        assert (
            await member.post("/api/v1/invitations/accept", json={"token": token})
        ).status_code == 204
        return member

    staff = await join("staff@example.com", "receptionist")
    manager = await join("mgr@example.com", "branch_admin")

    # New members reach nothing until given a doctor and branch.
    main = (await owner.get("/api/v1/locations")).json()[0]["id"]
    ids = {
        m["email"]: m["user_id"]
        for m in (await owner.get("/api/v1/organizations/me/members")).json()
    }
    grants = {"grant_staff_ids": [salon.staff_id], "location_ids": [main]}
    base = "/api/v1/organizations/me/members"
    assert (
        await owner.put(f"{base}/{ids['staff@example.com']}/access", json=grants)
    ).status_code == 200
    assert (
        await owner.put(f"{base}/{ids['mgr@example.com']}/access", json={"location_ids": [main]})
    ).status_code == 200

    for member in (staff, manager):
        assert (await member.get("/api/v1/services")).status_code == 200
        assert (await member.get("/api/v1/staff")).status_code == 200
        denied = await member.post("/api/v1/services", json={"name": "X", "duration_minutes": 30})
        assert denied.status_code == 403

    # Receptionists cannot change the team; branch admins can.
    assert (await staff.post("/api/v1/staff", json={"name": "X"})).status_code == 403
    assert (
        await staff.put(f"/api/v1/staff/{salon.staff_id}/availability", json={"rules": []})
    ).status_code == 403
    assert (await manager.post("/api/v1/staff", json={"name": "X"})).status_code == 201

    # Both book and see customers (patient scope is enforced in a later task).
    booking = salon.booking(local_start(3, 10))
    assert (await staff.post("/api/v1/appointments", json=booking)).status_code == 201
    assert (await staff.get("/api/v1/appointments")).status_code == 200
    assert (await staff.get("/api/v1/customers")).status_code == 200
    assert (await manager.get("/api/v1/customers")).status_code == 200
