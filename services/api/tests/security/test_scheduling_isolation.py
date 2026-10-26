import uuid
from typing import Any

from httpx import AsyncClient

from tests.helpers import ClientFactory, iso, local_day, local_start, make_salon, register


async def test_other_tenants_scheduling_data_is_invisible(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    salon_a = await make_salon(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    booked = await a.post("/api/v1/appointments", json=salon_a.booking(local_start(3, 10)))
    appointment_id = booked.json()["id"]
    exception = await a.post(
        f"/api/v1/staff/{salon_a.staff_id}/exceptions",
        json={"starts_at": iso(local_start(9, 0)), "ends_at": iso(local_start(10, 0))},
    )

    # Reads and writes by id answer 404, exactly like an id that does not exist.
    probes: list[tuple[str, str, dict[str, Any] | None]] = [
        ("get", f"/api/v1/services/{salon_a.service_id}", None),
        ("patch", f"/api/v1/services/{salon_a.service_id}", {"name": "hijacked"}),
        ("delete", f"/api/v1/services/{salon_a.service_id}", None),
        ("get", f"/api/v1/staff/{salon_a.staff_id}", None),
        ("patch", f"/api/v1/staff/{salon_a.staff_id}", {"name": "hijacked"}),
        ("get", f"/api/v1/staff/{salon_a.staff_id}/availability", None),
        ("put", f"/api/v1/staff/{salon_a.staff_id}/availability", {"rules": []}),
        ("get", f"/api/v1/staff/{salon_a.staff_id}/exceptions", None),
        (
            "post",
            f"/api/v1/staff/{salon_a.staff_id}/exceptions",
            {"starts_at": iso(local_start(5, 0)), "ends_at": iso(local_start(6, 0))},
        ),
        (
            "delete",
            f"/api/v1/staff/{salon_a.staff_id}/exceptions/{exception.json()['id']}",
            None,
        ),
        ("get", f"/api/v1/appointments/{appointment_id}", None),
        ("post", f"/api/v1/appointments/{appointment_id}/cancel", {}),
        (
            "post",
            f"/api/v1/appointments/{appointment_id}/reschedule",
            {"start_at": iso(local_start(3, 12))},
        ),
    ]
    for method, path, body in probes:
        response = await getattr(b, method)(path, **({"json": body} if body is not None else {}))
        assert response.status_code == 404, (method, path, response.text)
        assert response.json()["error"]["code"] == "not_found"

    # Lists never leak across tenants.
    for path in ("/api/v1/services", "/api/v1/staff", "/api/v1/appointments", "/api/v1/customers"):
        assert (await b.get(path)).json() == [], path

    # Org A's data is untouched.
    assert (await a.get(f"/api/v1/services/{salon_a.service_id}")).json()["name"] == "Haircut"
    assert (await a.get(f"/api/v1/appointments/{appointment_id}")).json()["status"] == "confirmed"
    assert len((await a.get(f"/api/v1/staff/{salon_a.staff_id}/availability")).json()["rules"]) == 7


async def test_cannot_book_or_query_another_tenants_service(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    salon_a = await make_salon(a, "a@example.com", "Alpha")
    salon_b = await make_salon(b, "b@example.com", "Beta")

    # B books A's service id: not found, and no appointment appears in A.
    r = await b.post("/api/v1/appointments", json=salon_a.booking(local_start(3, 10)))
    assert r.status_code == 404
    assert (await a.get("/api/v1/appointments")).json() == []

    # B uses A's staff id with its own service: not eligible, nothing booked.
    r = await b.post(
        "/api/v1/appointments", json=salon_b.booking(local_start(3, 10), staff_id=salon_a.staff_id)
    )
    assert r.status_code == 422
    assert (await b.get("/api/v1/appointments")).json() == []

    # Availability for A's service from B's session.
    avail = await b.get(
        "/api/v1/availability",
        params={"service_id": salon_a.service_id, "date": local_day(3)},
    )
    assert avail.status_code == 404

    # B cannot attach A's service to B's staff.
    mine = await b.patch(
        f"/api/v1/staff/{salon_b.staff_id}", json={"service_ids": [salon_a.service_id]}
    )
    assert mine.status_code == 422


async def test_same_slot_in_two_tenants_does_not_collide(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    salon_a = await make_salon(a, "a@example.com", "Alpha")
    salon_b = await make_salon(b, "b@example.com", "Beta")
    start = local_start(3, 10)
    assert (await a.post("/api/v1/appointments", json=salon_a.booking(start))).status_code == 201
    assert (await b.post("/api/v1/appointments", json=salon_b.booking(start))).status_code == 201


async def test_unknown_ids_and_unauthenticated_access(client: AsyncClient) -> None:
    for path in ("/api/v1/services", "/api/v1/staff", "/api/v1/appointments", "/api/v1/customers"):
        assert (await client.get(path)).status_code == 401, path
    assert (
        await client.get(
            "/api/v1/availability", params={"service_id": str(uuid.uuid4()), "date": "2030-01-01"}
        )
    ).status_code == 401
