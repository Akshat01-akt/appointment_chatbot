"""Attacker-perspective checks for specialties, qualifications and starter services."""

import uuid

from httpx import AsyncClient

from tests.dental_clinic import build_dental_clinic
from tests.helpers import ClientFactory, register

SP = "/api/v1/masters/specialties"
QU = "/api/v1/masters/qualifications"
STAFF = "/api/v1/staff"
SERVICES = "/api/v1/services"


async def _private_specialty(client: AsyncClient, name: str = "Secret Clinic") -> str:
    created = await client.post(
        SP,
        json={
            "name": name,
            "keywords": ["zebra stripes"],
            "starter_services": [{"name": "Secret Service", "duration_minutes": 20}],
        },
    )
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def test_other_clinics_doctor_cannot_receive_starter_services(
    client_factory: ClientFactory,
) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    sid = await _private_specialty(a)
    doctor = (await a.post(STAFF, json={"name": "Dr A", "specialty_id": sid})).json()
    assert (await b.post(f"{STAFF}/{doctor['id']}/starter-services")).status_code == 404
    assert (await b.get(SERVICES)).json() == []  # nothing was created in the attacker's clinic
    assert (await a.get(SERVICES)).json() == []  # or in the victim's


async def test_private_entries_never_reach_another_clinics_lists_or_public_pages(
    client_factory: ClientFactory,
) -> None:
    a = client_factory()
    b = await build_dental_clinic(client_factory())
    await register(a, "a@example.com", "Alpha")
    await _private_specialty(a)
    assert (await a.post(QU, json={"name": "SecretQual"})).status_code == 201
    names = [s["name"] for s in (await b.client.get(SP)).json()]
    assert "Secret Clinic" not in names
    assert "SecretQual" not in [q["name"] for q in (await b.client.get(QU)).json()]
    catalog = await client_factory().get(f"/api/v1/public/{b.slug}/catalog")
    assert "Secret" not in catalog.text


async def test_staff_update_ignores_ownership_and_identity_fields(
    client_factory: ClientFactory,
) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    org_b = await register(b, "b@example.com", "Beta")
    doctor = (await a.post(STAFF, json={"name": "Dr A"})).json()
    other_org = str(uuid.uuid4())
    for field in ("organization_id", "id", "user_id", "created_at"):
        value = other_org if field != "created_at" else "2000-01-01T00:00:00Z"
        r = await a.patch(f"{STAFF}/{doctor['id']}", json={"name": "Dr A2", field: value})
        assert r.status_code == 200, r.text
        assert r.json()["id"] == doctor["id"]
    assert (await b.get(f"{STAFF}/{doctor['id']}")).status_code == 404
    assert [s["id"] for s in (await a.get(STAFF)).json()] == [doctor["id"]]
    created = await a.post(STAFF, json={"name": "Dr B", "organization_id": str(org_b)})
    assert created.status_code == 201
    assert (await b.get(STAFF)).json() == []


async def test_specialty_text_is_stored_and_returned_as_plain_text(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    payload = '<img src=x onerror=alert(1)>"</script>'
    created = await client.post(
        SP,
        json={"name": payload, "starter_services": [{"name": payload, "duration_minutes": 10}]},
    )
    assert created.status_code == 201, created.text
    listed = await client.get(SP)
    assert listed.headers["content-type"].startswith("application/json")
    assert listed.headers.get("x-content-type-options", "nosniff") == "nosniff"
    assert payload in [s["name"] for s in listed.json()]


async def test_writes_and_copies_need_a_signed_in_user(
    client: AsyncClient, client_factory: ClientFactory
) -> None:
    anon = client_factory()
    assert (await anon.post(SP, json={"name": "X"})).status_code == 401
    assert (await anon.post(QU, json={"name": "X"})).status_code == 401
    assert (await anon.post(f"{STAFF}/{uuid.uuid4()}/starter-services")).status_code == 401
