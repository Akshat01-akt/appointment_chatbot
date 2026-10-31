import uuid

from httpx import AsyncClient
from sqlalchemy import text

from app.db.session import get_engine
from tests.helpers import register


async def _insert_specialty(name: str, org_id: str | None) -> str:
    sid = str(uuid.uuid4())
    async with get_engine().begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO specialties (id, organization_id, name, slug) "
                "VALUES (:id, :org, :name, :slug)"
            ),
            {"id": sid, "org": org_id, "name": name, "slug": name.lower()},
        )
        await conn.execute(
            text(
                "INSERT INTO specialty_starter_services (id, specialty_id, name, duration_minutes) "
                "VALUES (:id, :sid, 'Consultation', 20)"
            ),
            {"id": str(uuid.uuid4()), "sid": sid},
        )
    return sid


async def _org_id(name: str) -> str:
    async with get_engine().connect() as conn:
        found = await conn.execute(
            text("SELECT id FROM organizations WHERE name = :n"), {"n": name}
        )
    return str(found.scalar_one())


async def test_tables_exist_after_migration(client: AsyncClient) -> None:
    async with get_engine().connect() as conn:
        for table in ("specialties", "specialty_starter_services", "qualifications"):
            found = await conn.execute(text("SELECT to_regclass(:t)"), {"t": table})
            assert found.scalar() is not None


async def test_specialties_shared_only_and_private_isolated(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    org_a = await _org_id("Alpha")
    await _insert_specialty("Dermatology", None)
    other = (await client.get("/api/v1/masters/specialties")).json()
    assert [s["name"] for s in other] == ["Dermatology"]
    assert [x["name"] for x in other[0]["starter_services"]] == ["Consultation"]

    await register(client, "b@example.com", "Beta")  # logs in as B (cookie jar replaced)
    org_b = await _org_id("Beta")
    assert org_a != org_b
    await _insert_specialty("Secret B", org_b)
    names_b = [s["name"] for s in (await client.get("/api/v1/masters/specialties")).json()]
    assert sorted(names_b) == ["Dermatology", "Secret B"]


async def test_private_row_of_other_clinic_hidden(client_factory) -> None:  # type: ignore[no-untyped-def]
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    async with get_engine().connect() as conn:
        org_b = str(
            (await conn.execute(text("SELECT id FROM organizations WHERE name='Beta'"))).scalar()
        )
    await _insert_specialty("Shared", None)
    await _insert_specialty("Private B", org_b)
    assert [s["name"] for s in (await a.get("/api/v1/masters/specialties")).json()] == ["Shared"]
    assert len((await b.get("/api/v1/masters/specialties")).json()) == 2


async def test_qualifications_shared_and_private(client_factory) -> None:  # type: ignore[no-untyped-def]
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    async with get_engine().connect() as conn:
        org_b = str(
            (await conn.execute(text("SELECT id FROM organizations WHERE name='Beta'"))).scalar()
        )
    async with get_engine().begin() as conn:
        await conn.execute(
            text("INSERT INTO qualifications (id, name) VALUES (gen_random_uuid(), 'MBBS')")
        )
        await conn.execute(
            text(
                "INSERT INTO qualifications (id, organization_id, name) VALUES (gen_random_uuid(), :o, 'Fellowship B')"
            ),
            {"o": org_b},
        )
    assert [q["name"] for q in (await a.get("/api/v1/masters/qualifications")).json()] == ["MBBS"]
    assert len((await b.get("/api/v1/masters/qualifications")).json()) == 2


async def test_unique_name_case_insensitive_per_scope(client: AsyncClient) -> None:
    await _insert_specialty("Cardiology", None)
    try:
        await _insert_specialty("CARDIOLOGY", None)
    except Exception as exc:  # noqa: BLE001
        assert "uq_specialties_org_name" in str(exc)
    else:
        raise AssertionError("duplicate shared name accepted")


async def test_requires_authentication(client: AsyncClient) -> None:
    for path in ("specialties", "qualifications", "roles"):
        assert (await client.get(f"/api/v1/masters/{path}")).status_code == 401


async def test_roles_are_the_five_clinic_roles(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    roles = (await client.get("/api/v1/masters/roles")).json()
    assert [r["value"] for r in roles] == [
        "owner",
        "clinic_admin",
        "branch_admin",
        "doctor",
        "receptionist",
    ]
    assert all(r["label"] for r in roles)
