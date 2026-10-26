from typing import Any

from httpx import AsyncClient

from tests.helpers import (
    ClientFactory,
    Outbox,
    Salon,
    iso,
    local_day,
    local_start,
    make_salon,
    register,
    token_from,
    verify_email,
)

DOWNTOWN = {"name": "Downtown", "timezone": "Asia/Kolkata"}


def z(moment: Any) -> str:
    return str(moment.isoformat()).replace("+00:00", "Z")


async def _main_branch(client: AsyncClient) -> str:
    branch_id: str = (await client.get("/api/v1/locations")).json()[0]["id"]
    return branch_id


async def _new_branch(client: AsyncClient, **fields: Any) -> str:
    r = await client.post("/api/v1/locations", json={**DOWNTOWN, **fields})
    assert r.status_code == 201, r.text
    branch_id: str = r.json()["id"]
    return branch_id


async def _assign(client: AsyncClient, staff_id: str, *branch_ids: str) -> None:
    r = await client.put(
        f"/api/v1/staff/{staff_id}/locations", json={"location_ids": list(branch_ids)}
    )
    assert r.status_code == 200, r.text


def _rule(weekday: int, start: str, end: str, branch_id: str | None = None) -> dict[str, Any]:
    rule: dict[str, Any] = {"weekday": weekday, "start_time": start, "end_time": end}
    if branch_id is not None:
        rule["location_id"] = branch_id
    return rule


async def _put_hours(salon: Salon, rules: list[dict[str, Any]]) -> Any:
    return await salon.client.put(
        f"/api/v1/staff/{salon.staff_id}/availability", json={"rules": rules}
    )


async def _two_branch_doctor(salon: Salon) -> tuple[str, str]:
    """Main mornings (09-13) and Downtown afternoons (14-18), every day."""
    main = await _main_branch(salon.client)
    downtown = await _new_branch(salon.client)
    await _assign(salon.client, salon.staff_id, main, downtown)
    rules = [_rule(d, "09:00:00", "13:00:00", main) for d in range(7)] + [
        _rule(d, "14:00:00", "18:00:00", downtown) for d in range(7)
    ]
    r = await _put_hours(salon, rules)
    assert r.status_code == 200, r.text
    return main, downtown


async def _slots(salon: Salon, days_ahead: int = 3) -> list[dict[str, Any]]:
    r = await salon.client.get(
        "/api/v1/availability",
        params={"service_id": salon.service_id, "date": local_day(days_ahead)},
    )
    assert r.status_code == 200, r.text
    slots: list[dict[str, Any]] = r.json()
    return slots


def _error(response: Any) -> str:
    code: str = response.json()["error"]["code"]
    return code


# ------------------------------------------------------------------------- default branch


async def test_single_branch_org_hours_and_staff_default_to_that_branch(
    client: AsyncClient,
) -> None:
    salon = await make_salon(client)
    main = await _main_branch(client)
    staff_branches = (await client.get(f"/api/v1/staff/{salon.staff_id}/locations")).json()
    assert staff_branches == {"location_ids": [main]}
    rules = (await client.get(f"/api/v1/staff/{salon.staff_id}/availability")).json()["rules"]
    assert len(rules) == 7 and {r["location_id"] for r in rules} == {main}


async def test_new_staff_is_not_auto_assigned_when_there_are_several_branches(
    client: AsyncClient,
) -> None:
    salon = await make_salon(client)
    await _new_branch(client)
    created = await client.post(
        "/api/v1/staff", json={"name": "Dev Patel", "service_ids": [salon.service_id]}
    )
    assert created.status_code == 201
    assigned = await client.get(f"/api/v1/staff/{created.json()['id']}/locations")
    assert assigned.json() == {"location_ids": []}


# --------------------------------------------------------------------------- hours rules


async def test_hours_need_a_branch_when_the_org_has_several(client: AsyncClient) -> None:
    salon = await make_salon(client)
    main = await _main_branch(client)
    downtown = await _new_branch(client)
    await _assign(client, salon.staff_id, main, downtown)
    r = await _put_hours(salon, [_rule(0, "09:00:00", "13:00:00")])
    assert r.status_code == 422
    assert _error(r) == "branch_required"


async def test_hours_at_a_branch_the_doctor_is_not_assigned_to_are_refused(
    client_factory: ClientFactory,
) -> None:
    a, b = client_factory(), client_factory()
    salon = await make_salon(a)
    downtown = await _new_branch(a)  # the doctor stays at Main only
    r = await _put_hours(salon, [_rule(0, "09:00:00", "13:00:00", downtown)])
    assert r.status_code == 422
    assert _error(r) == "staff_not_at_branch"

    await register(b, "b@example.com", "Beta")
    foreign = await _main_branch(b)
    r = await _put_hours(salon, [_rule(0, "09:00:00", "13:00:00", foreign)])
    assert r.status_code == 422
    assert _error(r) == "staff_not_at_branch"


async def test_hours_at_an_inactive_branch_are_refused(client: AsyncClient) -> None:
    salon = await make_salon(client)
    main = await _main_branch(client)
    downtown = await _new_branch(client)
    await _assign(client, salon.staff_id, main, downtown)
    off = await client.patch(f"/api/v1/locations/{downtown}", json={"is_active": False})
    assert off.status_code == 200
    r = await _put_hours(salon, [_rule(0, "09:00:00", "13:00:00", downtown)])
    assert r.status_code == 422
    assert _error(r) == "staff_not_at_branch"


async def test_overlapping_hours_are_refused_across_and_within_branches(
    client: AsyncClient,
) -> None:
    salon = await make_salon(client)
    main = await _main_branch(client)
    downtown = await _new_branch(client)
    await _assign(client, salon.staff_id, main, downtown)

    across = await _put_hours(
        salon, [_rule(0, "09:00:00", "13:00:00", main), _rule(0, "12:00:00", "15:00:00", downtown)]
    )
    assert across.status_code == 422
    assert _error(across) == "overlapping_hours"
    within = await _put_hours(
        salon, [_rule(0, "09:00:00", "13:00:00", main), _rule(0, "12:00:00", "15:00:00", main)]
    )
    assert within.status_code == 422
    assert _error(within) == "overlapping_hours"

    back_to_back = await _put_hours(
        salon, [_rule(0, "09:00:00", "13:00:00", main), _rule(0, "13:00:00", "15:00:00", downtown)]
    )
    assert back_to_back.status_code == 200, back_to_back.text
    assert [r["location_id"] for r in back_to_back.json()["rules"]] == [main, downtown]


# ------------------------------------------------------------------------ slots / booking


async def test_slots_and_bookings_carry_the_branch_of_the_matched_slot(
    client: AsyncClient,
) -> None:
    salon = await make_salon(client)
    main, downtown = await _two_branch_doctor(salon)

    slots = {s["start_at"]: s["location_id"] for s in await _slots(salon)}
    assert slots[z(local_start(3, 10))] == main
    assert slots[z(local_start(3, 15))] == downtown
    assert z(local_start(3, 13, 30)) not in slots

    booked = await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 15)))
    assert booked.status_code == 201, booked.text
    assert booked.json()["location_id"] == downtown
    assert booked.json()["location_name"] == "Downtown"
    appointment_id = booked.json()["id"]
    fetched = (await client.get(f"/api/v1/appointments/{appointment_id}")).json()
    assert (fetched["location_id"], fetched["location_name"]) == (downtown, "Downtown")

    moved = await client.post(
        f"/api/v1/appointments/{appointment_id}/reschedule",
        json={"start_at": iso(local_start(3, 10))},
    )
    assert moved.status_code == 200, moved.text
    assert (moved.json()["location_id"], moved.json()["location_name"]) == (main, "Main")


async def test_deactivated_branch_offers_no_slots(client: AsyncClient) -> None:
    salon = await make_salon(client)
    main, downtown = await _two_branch_doctor(salon)

    off = await client.patch(f"/api/v1/locations/{downtown}", json={"is_active": False})
    assert off.status_code == 200, off.text
    slots = await _slots(salon)
    assert slots and {s["location_id"] for s in slots} == {main}
    refused = await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 15)))
    assert refused.status_code == 409

    on = await client.patch(f"/api/v1/locations/{downtown}", json={"is_active": True})
    assert on.status_code == 200
    assert {s["location_id"] for s in await _slots(salon)} == {main, downtown}


# ---------------------------------------------------------------- staff branch assignment


async def test_staff_branch_assignment_is_listed_and_replaced(
    client_factory: ClientFactory,
) -> None:
    a, b = client_factory(), client_factory()
    salon = await make_salon(a)
    main = await _main_branch(a)
    downtown = await _new_branch(a)

    r = await a.put(
        f"/api/v1/staff/{salon.staff_id}/locations", json={"location_ids": [downtown, main]}
    )
    assert r.status_code == 200, r.text
    assert set(r.json()["location_ids"]) == {main, downtown}
    listed = (await a.get(f"/api/v1/staff/{salon.staff_id}/locations")).json()
    assert set(listed["location_ids"]) == {main, downtown}

    await register(b, "b@example.com", "Beta")
    foreign = await _main_branch(b)
    for bad in (foreign, "00000000-0000-0000-0000-000000000001"):
        r = await a.put(
            f"/api/v1/staff/{salon.staff_id}/locations", json={"location_ids": [main, bad]}
        )
        assert r.status_code == 422
        assert _error(r) == "unknown_location"
    listed = (await a.get(f"/api/v1/staff/{salon.staff_id}/locations")).json()
    assert set(listed["location_ids"]) == {main, downtown}


async def test_removing_doctor_from_branch_with_future_booking_is_refused(
    client: AsyncClient,
) -> None:
    salon = await make_salon(client)
    main, _ = await _two_branch_doctor(salon)
    booked = await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 15)))
    assert booked.status_code == 201

    r = await client.put(f"/api/v1/staff/{salon.staff_id}/locations", json={"location_ids": [main]})
    assert r.status_code == 409
    assert _error(r) == "staff_has_bookings"

    cancelled = await client.post(f"/api/v1/appointments/{booked.json()['id']}/cancel", json={})
    assert cancelled.status_code == 200
    r = await client.put(f"/api/v1/staff/{salon.staff_id}/locations", json={"location_ids": [main]})
    assert r.status_code == 200, r.text
    # Hours at the branch the doctor left are gone with the assignment.
    rules = (await client.get(f"/api/v1/staff/{salon.staff_id}/availability")).json()["rules"]
    assert len(rules) == 7 and {x["location_id"] for x in rules} == {main}


async def test_staff_branch_assignment_needs_access_manage(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = client_factory()
    salon = await make_salon(owner)
    await verify_email(owner, outbox, "owner@example.com")
    invite = await owner.post(
        "/api/v1/organizations/me/invitations",
        json={"email": "desk@example.com", "role": "receptionist"},
    )
    assert invite.status_code == 201, invite.text
    desk = client_factory()
    await register(desk, "desk@example.com")
    await verify_email(desk, outbox, "desk@example.com")
    token = token_from(outbox, "desk@example.com", "invited")
    assert (await desk.post("/api/v1/invitations/accept", json={"token": token})).status_code == 204

    path = f"/api/v1/staff/{salon.staff_id}/locations"
    assert (await desk.get(path)).status_code == 403
    assert (await desk.put(path, json={"location_ids": []})).status_code == 403


# ------------------------------------------------------------------------- last branch


async def test_last_active_branch_cannot_be_deleted_or_deactivated(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    main = await _main_branch(client)
    r = await client.delete(f"/api/v1/locations/{main}")
    assert r.status_code == 409 and _error(r) == "last_branch"
    r = await client.patch(f"/api/v1/locations/{main}", json={"is_active": False})
    assert r.status_code == 409 and _error(r) == "last_branch"

    downtown = await _new_branch(client)
    assert (
        await client.patch(f"/api/v1/locations/{main}", json={"is_active": False})
    ).status_code == 200
    r = await client.delete(f"/api/v1/locations/{downtown}")
    assert r.status_code == 409 and _error(r) == "last_branch"
    r = await client.patch(f"/api/v1/locations/{downtown}", json={"is_active": False})
    assert r.status_code == 409 and _error(r) == "last_branch"
    assert (await client.delete(f"/api/v1/locations/{main}")).status_code == 204
