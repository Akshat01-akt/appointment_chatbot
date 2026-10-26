import asyncio
from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.db.session import get_engine
from tests.helpers import ClientFactory, add_staff, iso, local_start, make_salon

pytestmark = pytest.mark.integration


async def _count(where: str = "TRUE") -> int:
    query = text(f"SELECT count(*) FROM appointments WHERE {where}")  # noqa: S608
    async with get_engine().connect() as conn:
        return int((await conn.execute(query)).scalar_one())


async def test_simultaneous_requests_for_one_slot_book_exactly_once(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    salon = await make_salon(owner)
    start = local_start(3, 10)

    clients = [owner]
    for _ in range(9):
        c = client_factory()
        await c.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "correct horse battery staple"},
        )
        clients.append(c)

    results = await asyncio.gather(
        *[
            c.post(
                "/api/v1/appointments",
                json=salon.booking(
                    start,
                    staff_id=salon.staff_id,
                    customer={"name": f"C{i}", "email": f"c{i}@example.com"},
                ),
            )
            for i, c in enumerate(clients)
        ]
    )
    codes = sorted(r.status_code for r in results)
    assert codes == [201] + [409] * 9, codes
    assert await _count("status = 'CONFIRMED'") == 1


async def test_simultaneous_unassigned_requests_never_double_book_a_person(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    salon = await make_salon(owner)
    second = await add_staff(salon, "Dev Patel")
    start = local_start(3, 10)

    clients = [owner]
    for _ in range(5):
        c = client_factory()
        await c.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "correct horse battery staple"},
        )
        clients.append(c)

    results = await asyncio.gather(
        *[
            c.post(
                "/api/v1/appointments",
                json=salon.booking(start, customer={"name": f"C{i}", "email": f"c{i}@example.com"}),
            )
            for i, c in enumerate(clients)
        ]
    )
    ok = [r for r in results if r.status_code == 201]
    assert len(ok) == 2, [r.status_code for r in results]
    assert {r.json()["staff_id"] for r in ok} == {salon.staff_id, second}
    assert all(r.status_code in (201, 409) for r in results)
    assert await _count("status = 'CONFIRMED'") == 2


async def test_concurrent_retries_with_one_idempotency_key_create_one_booking(
    client_factory: ClientFactory,
) -> None:
    owner = client_factory()
    salon = await make_salon(owner)
    body = salon.booking(local_start(3, 10))
    clients = [owner]
    for _ in range(4):
        c = client_factory()
        await c.post(
            "/api/v1/auth/login",
            json={"email": "owner@example.com", "password": "correct horse battery staple"},
        )
        clients.append(c)

    results = await asyncio.gather(
        *[
            c.post(
                "/api/v1/appointments", json=body, headers={"Idempotency-Key": "same-key-123456"}
            )
            for c in clients
        ]
    )
    assert {r.status_code for r in results} <= {201, 409}
    assert [r.status_code for r in results].count(201) >= 1
    ids = {r.json()["id"] for r in results if r.status_code == 201}
    assert len(ids) == 1
    assert await _count() == 1


async def test_database_itself_rejects_overlapping_confirmed_appointments(
    client: AsyncClient,
) -> None:
    """The exclusion constraint is the last line of defence even if application checks are bypassed."""
    salon = await make_salon(client)
    start = local_start(3, 10)
    first = await client.post("/api/v1/appointments", json=salon.booking(start))
    assert first.status_code == 201

    insert = text(
        """
        INSERT INTO appointments (id, organization_id, customer_id, staff_id, service_id,
            location_id, start_at, end_at, blocked_start, blocked_end, status)
        SELECT gen_random_uuid(), organization_id, customer_id, staff_id, service_id,
            location_id, :s, :e, :s, :e, :status FROM appointments LIMIT 1
        """
    )
    overlapping = {"s": start + timedelta(minutes=10), "e": start + timedelta(minutes=40)}
    with pytest.raises(IntegrityError, match="ex_appointments_no_overlap"):
        async with get_engine().begin() as conn:
            await conn.execute(insert, {**overlapping, "status": "CONFIRMED"})

    # Cancelled rows do not block, and a back-to-back appointment is allowed.
    async with get_engine().begin() as conn:
        await conn.execute(insert, {**overlapping, "status": "CANCELLED"})
        await conn.execute(
            insert,
            {
                "s": start + timedelta(minutes=30),
                "e": start + timedelta(minutes=60),
                "status": "CONFIRMED",
            },
        )
    assert iso(start)
