import pytest
from httpx import AsyncClient
from sqlalchemy import func, select

from app.db.session import get_engine
from app.models.location import Location
from tests.helpers import local_start, make_salon, register

BRANCH = {"name": "Downtown", "timezone": "Asia/Kolkata"}


async def test_registration_creates_one_main_branch_with_org_timezone(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha", timezone="Asia/Tokyo")
    branches = (await client.get("/api/v1/locations")).json()
    assert len(branches) == 1
    assert branches[0]["name"] == "Main"
    assert branches[0]["timezone"] == "Asia/Tokyo"
    assert branches[0]["is_active"] is True
    assert branches[0]["phone"] is None and branches[0]["email"] is None


async def test_registration_without_organization_creates_no_branch(client: AsyncClient) -> None:
    await register(client, "a@example.com")
    async with get_engine().connect() as conn:
        assert (await conn.execute(select(func.count()).select_from(Location))).scalar_one() == 0


async def test_owner_creates_second_branch_with_contact(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    r = await client.post(
        "/api/v1/locations", json={**BRANCH, "phone": "+91 99999 00000", "email": "dt@example.com"}
    )
    assert r.status_code == 201
    body = r.json()
    assert body["phone"] == "+91 99999 00000" and body["email"] == "dt@example.com"
    assert body["is_active"] is True
    assert len((await client.get("/api/v1/locations")).json()) == 2


async def test_branch_fields_update(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    created = (await client.post("/api/v1/locations", json=BRANCH)).json()
    r = await client.patch(
        f"/api/v1/locations/{created['id']}",
        json={"name": "Uptown", "phone": "123", "email": "up@example.com", "address": "1 Rd"},
    )
    assert r.status_code == 200
    body = r.json()
    assert (body["name"], body["phone"], body["email"], body["address"]) == (
        "Uptown",
        "123",
        "up@example.com",
        "1 Rd",
    )


async def test_branch_without_bookings_can_be_deactivated_and_reactivated(
    client: AsyncClient,
) -> None:
    await register(client, "a@example.com", "Alpha")
    created = (await client.post("/api/v1/locations", json=BRANCH)).json()
    off = await client.patch(f"/api/v1/locations/{created['id']}", json={"is_active": False})
    assert off.status_code == 200 and off.json()["is_active"] is False
    on = await client.patch(f"/api/v1/locations/{created['id']}", json={"is_active": True})
    assert on.json()["is_active"] is True


@pytest.mark.xfail(strict=True, reason="needs appointments.location_id (Task 4)")
async def test_deleting_branch_with_appointments_is_refused(client: AsyncClient) -> None:
    salon = await make_salon(client)
    branch_id = (await client.get("/api/v1/locations")).json()[0]["id"]
    assert (
        await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 10)))
    ).status_code == 201
    r = await client.delete(f"/api/v1/locations/{branch_id}")
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "branch_in_use"


@pytest.mark.xfail(strict=True, reason="needs appointments.location_id (Task 4)")
async def test_deactivating_branch_with_future_bookings_is_refused(client: AsyncClient) -> None:
    salon = await make_salon(client)
    branch_id = (await client.get("/api/v1/locations")).json()[0]["id"]
    assert (
        await client.post("/api/v1/appointments", json=salon.booking(local_start(3, 10)))
    ).status_code == 201
    r = await client.patch(f"/api/v1/locations/{branch_id}", json={"is_active": False})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "branch_has_bookings"
