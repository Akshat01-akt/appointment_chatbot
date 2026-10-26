import asyncio

import pytest
from httpx import AsyncClient

from tests.helpers import PASSWORD, ClientFactory, Salon, local_start, make_salon

pytestmark = pytest.mark.integration


async def _second_session(client_factory: ClientFactory) -> AsyncClient:
    c = client_factory()
    r = await c.post(
        "/api/v1/auth/login", json={"email": "owner@example.com", "password": PASSWORD}
    )
    assert r.status_code == 200, r.text
    return c


async def _doctor_at_two_branches(salon: Salon) -> tuple[str, str]:
    client = salon.client
    main = (await client.get("/api/v1/locations")).json()[0]["id"]
    downtown = (
        await client.post(
            "/api/v1/locations", json={"name": "Downtown", "timezone": "Asia/Kolkata"}
        )
    ).json()["id"]
    r = await client.put(
        f"/api/v1/staff/{salon.staff_id}/locations", json={"location_ids": [main, downtown]}
    )
    assert r.status_code == 200, r.text
    rules = [
        {"weekday": d, "start_time": "09:00:00", "end_time": "13:00:00", "location_id": main}
        for d in range(7)
    ] + [
        {"weekday": d, "start_time": "14:00:00", "end_time": "18:00:00", "location_id": downtown}
        for d in range(7)
    ]
    r = await client.put(f"/api/v1/staff/{salon.staff_id}/availability", json={"rules": rules})
    assert r.status_code == 200, r.text
    return main, downtown


async def _confirmed_at(client: AsyncClient, branch_id: str) -> int:
    rows = (await client.get("/api/v1/appointments")).json()
    return sum(1 for a in rows if a["status"] == "confirmed" and a["location_id"] == branch_id)


@pytest.mark.parametrize("round_", range(3))
async def test_booking_and_deactivating_its_branch_never_both_succeed(
    client_factory: ClientFactory, round_: int
) -> None:
    owner = client_factory()
    salon = await make_salon(owner)
    _, downtown = await _doctor_at_two_branches(salon)
    other = await _second_session(client_factory)

    booking, closing = await asyncio.gather(
        owner.post("/api/v1/appointments", json=salon.booking(local_start(3, 15))),
        other.patch(f"/api/v1/locations/{downtown}", json={"is_active": False}),
    )
    assert {booking.status_code, closing.status_code} in ({201, 409}, {409, 200}), (
        booking.text,
        closing.text,
    )
    branch = (await owner.get(f"/api/v1/locations/{downtown}")).json()
    booked = await _confirmed_at(owner, downtown)
    assert not (booked and not branch["is_active"]), "a future booking at an inactive branch"


@pytest.mark.parametrize("round_", range(3))
async def test_booking_and_removing_the_doctor_from_its_branch_never_both_succeed(
    client_factory: ClientFactory, round_: int
) -> None:
    owner = client_factory()
    salon = await make_salon(owner)
    main, downtown = await _doctor_at_two_branches(salon)
    other = await _second_session(client_factory)

    booking, removal = await asyncio.gather(
        owner.post("/api/v1/appointments", json=salon.booking(local_start(3, 15))),
        other.put(f"/api/v1/staff/{salon.staff_id}/locations", json={"location_ids": [main]}),
    )
    assert {booking.status_code, removal.status_code} in ({201, 409}, {409, 200}), (
        booking.text,
        removal.text,
    )
    assigned = (await owner.get(f"/api/v1/staff/{salon.staff_id}/locations")).json()
    booked = await _confirmed_at(owner, downtown)
    assert not (booked and downtown not in assigned["location_ids"])
