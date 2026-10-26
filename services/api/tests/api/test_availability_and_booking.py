from datetime import datetime, timedelta

from httpx import AsyncClient

from tests.helpers import (
    Salon,
    add_staff,
    iso,
    local_day,
    local_start,
    make_salon,
)


def z(moment: datetime) -> str:
    """The format the API uses for UTC timestamps."""
    return moment.isoformat().replace("+00:00", "Z")


async def _slots(salon: Salon, days_ahead: int = 3, **params: str) -> list[dict[str, str]]:
    r = await salon.client.get(
        "/api/v1/availability",
        params={"service_id": salon.service_id, "date": local_day(days_ahead), **params},
    )
    assert r.status_code == 200, r.text
    slots: list[dict[str, str]] = r.json()
    return slots


async def test_availability_lists_slots_inside_working_hours(client: AsyncClient) -> None:
    salon = await make_salon(client)
    slots = await _slots(salon)
    starts = [s["start_at"] for s in slots]
    assert z(local_start(3, 9)) in starts
    assert z(local_start(3, 16, 30)) in starts
    assert z(local_start(3, 16, 45)) not in starts  # would end after closing
    assert len(slots) == 31  # 09:00 .. 16:30, every 15 minutes, 30-minute service


async def test_booked_time_disappears_from_availability_and_returns_after_cancel(
    client: AsyncClient,
) -> None:
    salon = await make_salon(client)
    start = local_start(3, 10)
    booked = await client.post("/api/v1/appointments", json=salon.booking(start))
    assert booked.status_code == 201

    before = {s["start_at"] for s in await _slots(salon)}
    assert z(start - timedelta(minutes=30)) in before  # ends exactly when the booking starts
    for blocked in (start - timedelta(minutes=15), start, start + timedelta(minutes=15)):
        assert z(blocked) not in before
    assert z(start + timedelta(minutes=30)) in before

    cancelled = await client.post(f"/api/v1/appointments/{booked.json()['id']}/cancel", json={})
    assert cancelled.status_code == 200
    after = {s["start_at"] for s in await _slots(salon)}
    assert len(after) == len(before) + 3


async def test_time_off_removes_slots(client: AsyncClient) -> None:
    salon = await make_salon(client)
    await client.post(
        f"/api/v1/staff/{salon.staff_id}/exceptions",
        json={"starts_at": iso(local_start(3, 0)), "ends_at": iso(local_start(4, 0))},
    )
    assert await _slots(salon, 3) == []
    assert await _slots(salon, 4) != []


async def test_create_appointment_and_view_it(client: AsyncClient) -> None:
    salon = await make_salon(client)
    start = local_start(3, 10)
    r = await client.post("/api/v1/appointments", json=salon.booking(start, notes="First visit"))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "confirmed"
    assert body["service_name"] == "Haircut" and body["staff_name"] == "Meera Shah"
    assert body["customer_name"] == "Priya Nair"

    listed = (await client.get("/api/v1/appointments")).json()
    assert [a["id"] for a in listed] == [body["id"]]
    assert (await client.get(f"/api/v1/appointments/{body['id']}")).json()["notes"] == "First visit"
    customers = (await client.get("/api/v1/customers")).json()
    assert [c["email"] for c in customers] == ["priya@example.com"]


async def test_same_customer_email_reuses_the_customer(client: AsyncClient) -> None:
    salon = await make_salon(client)
    await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 10)))
    await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 12)))
    assert len((await client.get("/api/v1/customers")).json()) == 1


async def test_cannot_book_taken_outside_hours_or_past_slots(client: AsyncClient) -> None:
    salon = await make_salon(client)
    start = local_start(3, 10)
    assert (await client.post("/api/v1/appointments", json=salon.booking(start))).status_code == 201

    taken = await client.post("/api/v1/appointments", json=salon.booking(start))
    assert taken.status_code == 409 and taken.json()["error"]["code"] == "slot_unavailable"
    overlap = await client.post(
        "/api/v1/appointments", json=salon.booking(start + timedelta(minutes=15))
    )
    assert overlap.status_code == 409

    assert (
        await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 20)))
    ).status_code == 409  # after closing
    assert (
        await client.post("/api/v1/appointments", json=salon.booking(local_start(-1, 10)))
    ).status_code == 409  # in the past
    assert (
        await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 8, 45)))
    ).status_code == 409  # not inside hours yet
    naive = await client.post(
        "/api/v1/appointments", json=salon.booking(start, start_at="2030-01-01T10:00:00")
    )
    assert naive.status_code == 422


async def test_buffers_are_part_of_the_blocked_time(client: AsyncClient) -> None:
    salon = await make_salon(client, buffer_before_minutes=15, buffer_after_minutes=15)
    start = local_start(3, 10)
    assert (await client.post("/api/v1/appointments", json=salon.booking(start))).status_code == 201
    # 10:00-10:30 plus 15 min buffers blocks 09:45-10:45, so a new 15-min-buffered slot needs 11:00.
    for minute_offset, expected in [(30, 409), (45, 409), (60, 201)]:
        r = await client.post(
            "/api/v1/appointments",
            json=salon.booking(start + timedelta(minutes=minute_offset), customer={"name": "Z"}),
        )
        assert r.status_code == expected, minute_offset


async def test_scheduler_assigns_a_free_staff_member(client: AsyncClient) -> None:
    salon = await make_salon(client)
    second = await add_staff(salon, "Dev Patel")
    start = local_start(3, 10)

    first = await client.post("/api/v1/appointments", json=salon.booking(start))
    other = await client.post(
        "/api/v1/appointments",
        json=salon.booking(start, customer={"name": "B", "email": "b@example.com"}),
    )
    third = await client.post(
        "/api/v1/appointments",
        json=salon.booking(start, customer={"name": "C", "email": "c@example.com"}),
    )
    assert first.status_code == other.status_code == 201
    assert {first.json()["staff_id"], other.json()["staff_id"]} == {salon.staff_id, second}
    assert third.status_code == 409  # both are busy

    chosen = await client.post(
        "/api/v1/appointments",
        json=salon.booking(local_start(3, 14), staff_id=second, customer={"name": "D"}),
    )
    assert chosen.json()["staff_id"] == second


async def test_staff_must_offer_the_service(client: AsyncClient) -> None:
    salon = await make_salon(client)
    nobody = (await client.post("/api/v1/staff", json={"name": "No services"})).json()["id"]
    r = await client.post(
        "/api/v1/appointments", json=salon.booking(local_start(3, 10), staff_id=nobody)
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "staff_not_eligible"

    await client.patch(f"/api/v1/services/{salon.service_id}", json={"is_active": False})
    inactive = await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 10)))
    assert inactive.status_code == 422 and inactive.json()["error"]["code"] == "service_inactive"


async def test_reschedule_moves_the_appointment_and_frees_the_old_time(
    client: AsyncClient,
) -> None:
    salon = await make_salon(client)
    old = local_start(3, 10)
    appt = (await client.post("/api/v1/appointments", json=salon.booking(old))).json()
    new = local_start(3, 15)

    moved = await client.post(
        f"/api/v1/appointments/{appt['id']}/reschedule", json={"start_at": iso(new)}
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["start_at"].startswith(new.strftime("%Y-%m-%dT%H:%M"))
    # The old time can be booked again; the new one cannot.
    assert (
        await client.post("/api/v1/appointments", json=salon.booking(old, customer={"name": "N"}))
    ).status_code == 201
    assert (
        await client.post("/api/v1/appointments", json=salon.booking(new, customer={"name": "M"}))
    ).status_code == 409


async def test_failed_reschedule_leaves_the_appointment_unchanged(client: AsyncClient) -> None:
    salon = await make_salon(client)
    a = (await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 10)))).json()
    await client.post(
        "/api/v1/appointments", json=salon.booking(local_start(3, 12), customer={"name": "B"})
    )

    clash = await client.post(
        f"/api/v1/appointments/{a['id']}/reschedule", json={"start_at": iso(local_start(3, 12))}
    )
    assert clash.status_code == 409
    after = (await client.get(f"/api/v1/appointments/{a['id']}")).json()
    assert after["start_at"] == a["start_at"] and after["status"] == "confirmed"

    # Moving by a few minutes within its own previous range is fine (it does not clash with itself).
    nudge = await client.post(
        f"/api/v1/appointments/{a['id']}/reschedule", json={"start_at": iso(local_start(3, 10, 15))}
    )
    assert nudge.status_code == 200


async def test_cancel_frees_the_slot_and_cannot_repeat(client: AsyncClient) -> None:
    salon = await make_salon(client)
    start = local_start(3, 10)
    appt = (await client.post("/api/v1/appointments", json=salon.booking(start))).json()

    cancelled = await client.post(
        f"/api/v1/appointments/{appt['id']}/cancel", json={"reason": "Customer asked"}
    )
    assert cancelled.json()["status"] == "cancelled"
    again = await client.post(f"/api/v1/appointments/{appt['id']}/cancel", json={})
    assert again.status_code == 409 and again.json()["error"]["code"] == "invalid_state"
    resched = await client.post(
        f"/api/v1/appointments/{appt['id']}/reschedule", json={"start_at": iso(local_start(3, 11))}
    )
    assert resched.status_code == 409

    rebooked = await client.post(
        "/api/v1/appointments", json=salon.booking(start, customer={"name": "Next"})
    )
    assert rebooked.status_code == 201
    only_cancelled = (
        await client.get("/api/v1/appointments", params={"status": "cancelled"})
    ).json()
    assert [a["id"] for a in only_cancelled] == [appt["id"]]


async def test_idempotency_key_replays_the_same_booking(client: AsyncClient) -> None:
    salon = await make_salon(client)
    body = salon.booking(local_start(3, 10))
    headers = {"Idempotency-Key": "retry-abc-12345"}

    first = await client.post("/api/v1/appointments", json=body, headers=headers)
    second = await client.post("/api/v1/appointments", json=body, headers=headers)
    assert first.status_code == second.status_code == 201
    assert first.json()["id"] == second.json()["id"]
    assert len((await client.get("/api/v1/appointments")).json()) == 1

    different = await client.post(
        "/api/v1/appointments", json=salon.booking(local_start(3, 12)), headers=headers
    )
    assert different.status_code == 409
    assert different.json()["error"]["code"] == "idempotency_conflict"
