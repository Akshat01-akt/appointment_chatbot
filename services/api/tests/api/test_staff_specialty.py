import asyncio
import uuid
from typing import Any

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_engine
from app.repositories.masters import MasterRepository
from tests.api.test_masters_seed import _alembic
from tests.dental_clinic import build_dental_clinic
from tests.helpers import ClientFactory, register

SP = "/api/v1/masters/specialties"
QU = "/api/v1/masters/qualifications"
STAFF = "/api/v1/staff"


async def _specialty(client: AsyncClient, name: str = "Sleep Clinic") -> str:
    body = {
        "name": name,
        "starter_services": [
            {"name": "Sleep Study", "description": "Overnight", "duration_minutes": 40},
            {"name": "Follow-up", "duration_minutes": 15},
        ],
    }
    created = await client.post(SP, json=body)
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def _qualification(client: AsyncClient, name: str = "FSleep") -> str:
    created = await client.post(QU, json={"name": name})
    assert created.status_code == 201, created.text
    return str(created.json()["id"])


async def _doctor(client: AsyncClient, **extra: object) -> dict[str, Any]:
    created = await client.post(STAFF, json={"name": "Dr Who", **extra})
    assert created.status_code == 201, created.text
    return dict(created.json())


async def test_set_specialty_and_qualifications_on_a_doctor(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    sid, q1, q2 = (
        await _specialty(client),
        await _qualification(client),
        await _qualification(client, "FSleep2"),
    )
    doc = await _doctor(client, specialty_id=sid, qualification_ids=[q1, q2, q1])
    assert doc["specialty_id"] == sid
    assert sorted(doc["qualification_ids"]) == sorted([q1, q2])
    got = (await client.get(f"{STAFF}/{doc['id']}")).json()
    assert got["specialty_id"] == sid
    assert (await client.get(STAFF)).json()[0]["specialty_id"] == sid
    cleared = await client.patch(
        f"{STAFF}/{doc['id']}", json={"specialty_id": None, "qualification_ids": [q2]}
    )
    assert cleared.json()["specialty_id"] is None
    assert cleared.json()["qualification_ids"] == [q2]
    untouched = await client.patch(f"{STAFF}/{doc['id']}", json={"name": "Dr New"})
    assert untouched.json()["qualification_ids"] == [q2]


async def test_other_clinics_private_ids_are_rejected(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    sid, qid = await _specialty(a), await _qualification(a)
    assert (await b.post(STAFF, json={"name": "X", "specialty_id": sid})).status_code == 422
    assert (await b.post(STAFF, json={"name": "X", "qualification_ids": [qid]})).status_code == 422
    mine = await _doctor(b)
    assert (await b.patch(f"{STAFF}/{mine['id']}", json={"specialty_id": sid})).status_code == 422
    r = await b.patch(f"{STAFF}/{mine['id']}", json={"qualification_ids": [qid]})
    assert r.status_code == 422
    unknown = str(uuid.uuid4())
    assert (await b.post(STAFF, json={"name": "X", "specialty_id": unknown})).status_code == 422


async def test_shared_ids_are_accepted(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    shared_s, shared_q = str(uuid.uuid4()), str(uuid.uuid4())
    async with get_engine().begin() as conn:
        await conn.execute(
            text("INSERT INTO specialties (id, name, slug) VALUES (:i, 'Shared S', 'shared-s')"),
            {"i": shared_s},
        )
        await conn.execute(
            text("INSERT INTO qualifications (id, name) VALUES (:i, 'Shared Q')"), {"i": shared_q}
        )
    doc = await _doctor(client, specialty_id=shared_s, qualification_ids=[shared_q])
    assert doc["specialty_id"] == shared_s


async def test_copy_creates_starter_services_and_links_them(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    sid = await _specialty(client)
    doc = await _doctor(client, specialty_id=sid)
    r = await client.post(f"{STAFF}/{doc['id']}/starter-services")
    assert r.status_code == 201, r.text
    made = r.json()
    assert {(s["name"], s["description"], s["duration_minutes"]) for s in made} == {
        ("Sleep Study", "Overnight", 40),
        ("Follow-up", None, 15),
    }
    assert all(s["is_active"] for s in made)
    got = (await client.get(f"{STAFF}/{doc['id']}")).json()
    assert sorted(got["service_ids"]) == sorted(s["id"] for s in made)
    assert len((await client.get("/api/v1/services")).json()) == 2


async def test_copy_twice_creates_no_duplicates(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    doc = await _doctor(client, specialty_id=await _specialty(client))
    await client.post(f"{STAFF}/{doc['id']}/starter-services")
    # A clinic that already has a service of that name (any case) keeps its own.
    await client.post("/api/v1/services", json={"name": "sleep study", "duration_minutes": 5})
    again = await client.post(f"{STAFF}/{doc['id']}/starter-services")
    assert again.status_code == 201
    assert again.json() == []
    assert len((await client.get("/api/v1/services")).json()) == 3


async def test_copy_needs_a_specialty(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    doc = await _doctor(client)
    assert (await client.post(f"{STAFF}/{doc['id']}/starter-services")).status_code == 422


async def test_editing_the_master_leaves_copied_services_unchanged(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    sid = await _specialty(client)
    doc = await _doctor(client, specialty_id=sid)
    await client.post(f"{STAFF}/{doc['id']}/starter-services")
    edit = await client.patch(
        f"{SP}/{sid}",
        json={
            "name": "Sleep Clinic",
            "starter_services": [{"name": "Other", "duration_minutes": 99}],
        },
    )
    assert edit.status_code == 200, edit.text
    names = {
        s["name"]: s["duration_minutes"] for s in (await client.get("/api/v1/services")).json()
    }
    assert names == {"Sleep Study": 40, "Follow-up": 15}
    assert len((await client.get(f"{STAFF}/{doc['id']}")).json()["service_ids"]) == 2


async def test_delete_specialty_in_use_end_to_end(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    sid = await _specialty(client)
    doc = await _doctor(client, specialty_id=sid)
    assert (await client.delete(f"{SP}/{sid}")).status_code == 409
    await client.patch(f"{STAFF}/{doc['id']}", json={"specialty_id": None})
    assert (await client.delete(f"{SP}/{sid}")).status_code == 204


async def test_specialty_in_use_contract(client: AsyncClient) -> None:
    async with AsyncSession(get_engine()) as db:
        assert await MasterRepository(db).specialty_in_use(uuid.uuid4()) is False


async def test_delete_qualification_in_use_returns_409(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    qid = await _qualification(client)
    doc = await _doctor(client, qualification_ids=[qid])
    assert (await client.delete(f"{QU}/{qid}")).status_code == 409
    assert qid in [q["id"] for q in (await client.get(QU)).json()]
    await client.patch(f"{STAFF}/{doc['id']}", json={"qualification_ids": []})
    assert (await client.delete(f"{QU}/{qid}")).status_code == 204


async def test_public_doctor_list_shows_specialty_and_qualifications(
    client_factory: ClientFactory,
) -> None:
    clinic = await build_dental_clinic(client_factory())
    sid, qid = await _specialty(clinic.client), await _qualification(clinic.client)
    rao = clinic.doctors["rao"]
    r = await clinic.client.patch(
        f"{STAFF}/{rao}", json={"specialty_id": sid, "qualification_ids": [qid]}
    )
    assert r.status_code == 200, r.text
    body = (await client_factory().get(f"/api/v1/public/{clinic.slug}/catalog")).json()
    doctors = {d["id"]: d for d in body["doctors"]}
    assert doctors[rao]["specialty"] == "Sleep Clinic"
    assert doctors[rao]["qualifications"] == ["FSleep"]
    other = doctors[clinic.doctors["shah"]]  # no specialty: still listed
    assert other["specialty"] is None
    assert other["qualifications"] == []
    assert len(body["doctors"]) == len(clinic.doctors)


async def test_migration_0015_round_trip(client: AsyncClient) -> None:
    try:
        await asyncio.to_thread(_alembic, "downgrade", "0014")
        async with get_engine().connect() as conn:
            cols = (
                (
                    await conn.execute(
                        text(
                            "SELECT column_name FROM information_schema.columns "
                            "WHERE table_name = 'staff'"
                        )
                    )
                )
                .scalars()
                .all()
            )
            tables = (
                await conn.execute(text("SELECT to_regclass('public.staff_qualifications')"))
            ).scalar_one()
        assert "specialty_id" not in cols
        assert tables is None
    finally:
        await asyncio.to_thread(_alembic, "upgrade", "head")
    async with get_engine().connect() as conn:
        assert (
            await conn.execute(text("SELECT to_regclass('public.staff_qualifications')"))
        ).scalar_one() is not None
