import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_engine
from tests.helpers import ClientFactory, Outbox, make_salon, register, verify_email

SP = "/api/v1/masters/specialties"
QU = "/api/v1/masters/qualifications"


async def _shared(table: str, name: str) -> None:
    sql = {
        "specialties": "INSERT INTO specialties (id, name, slug) VALUES (:id, :n, :s)",
        "qualifications": "INSERT INTO qualifications (id, name) VALUES (:id, :n)",
    }[table]
    async with get_engine().begin() as conn:
        await conn.execute(text(sql), {"id": str(uuid.uuid4()), "n": name, "s": name.lower()})


def _body(name: str, **extra: object) -> dict[str, object]:
    return {
        "name": name,
        "keywords": ["k"],
        "starter_services": [{"name": "Visit", "description": "d", "duration_minutes": 25}],
        **extra,
    }


async def test_owner_creates_custom_specialty_and_other_clinic_does_not_see_it(
    client_factory: ClientFactory,
) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    created = await a.post(SP, json=_body("Sleep Clinic"))
    assert created.status_code == 201, created.text
    row = created.json()
    assert row["organization_id"] is not None
    assert row["slug"] == "sleep-clinic"
    assert [(s["name"], s["duration_minutes"]) for s in row["starter_services"]] == [("Visit", 25)]
    assert "Sleep Clinic" in [s["name"] for s in (await a.get(SP)).json()]
    assert "Sleep Clinic" not in [s["name"] for s in (await b.get(SP)).json()]


async def test_starter_service_duration_must_be_positive(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    bad = _body("X1", starter_services=[{"name": "V", "duration_minutes": 0}])
    assert (await client.post(SP, json=bad)).status_code == 422


async def test_specialty_name_collisions(client_factory: ClientFactory) -> None:
    await _shared("specialties", "Zoology")
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    for variant in ("Zoology", "zOOLOGY", "  zoology  "):
        r = await a.post(SP, json=_body(variant))
        assert r.status_code == 409, variant
    assert (await a.post(SP, json=_body("Mine"))).status_code == 201
    for variant in ("Mine", "MINE", " mine "):
        assert (await a.post(SP, json=_body(variant))).status_code == 409, variant
    # Same name is fine in another clinic.
    assert (await b.post(SP, json=_body("Mine"))).status_code == 201


async def test_edit_replaces_starters_and_rename_collides(client: AsyncClient) -> None:
    await _shared("specialties", "Zoology")
    await register(client, "a@example.com", "Alpha")
    sid = (await client.post(SP, json=_body("Mine"))).json()["id"]
    other = (await client.post(SP, json=_body("Other"))).json()["id"]
    edited = await client.patch(
        f"{SP}/{sid}",
        json={"name": "Mine Two", "starter_services": [{"name": "New", "duration_minutes": 10}]},
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["name"] == "Mine Two"
    assert [s["name"] for s in edited.json()["starter_services"]] == ["New"]
    for name in ("zoology", " OTHER "):
        assert (await client.patch(f"{SP}/{sid}", json={"name": name})).status_code == 409
    # Renaming to its own name (different case) is not a collision.
    assert (await client.patch(f"{SP}/{other}", json={"name": "OTHER"})).status_code == 200
    # Omitting starter_services leaves them alone.
    kept = await client.patch(f"{SP}/{sid}", json={"keywords": ["z"]})
    assert [s["name"] for s in kept.json()["starter_services"]] == ["New"]


async def test_shared_rows_cannot_be_edited_or_deleted(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    await _shared("specialties", "Zoology")
    await _shared("qualifications", "BZ")
    sid = next(s["id"] for s in (await client.get(SP)).json() if s["name"] == "Zoology")
    qid = next(q["id"] for q in (await client.get(QU)).json() if q["name"] == "BZ")
    assert (await client.patch(f"{SP}/{sid}", json={"name": "Q"})).status_code == 403
    assert (await client.delete(f"{SP}/{sid}")).status_code == 403
    assert (await client.delete(f"{QU}/{qid}")).status_code == 403


async def test_other_clinics_row_is_not_found(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    sid = (await a.post(SP, json=_body("Mine"))).json()["id"]
    assert (await b.patch(f"{SP}/{sid}", json={"name": "Z"})).status_code == 404
    assert (await b.delete(f"{SP}/{sid}")).status_code == 404


async def test_delete_private_specialty(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    sid = (await client.post(SP, json=_body("Mine"))).json()["id"]
    assert (await client.delete(f"{SP}/{sid}")).status_code == 204
    assert "Mine" not in [s["name"] for s in (await client.get(SP)).json()]
    async with get_engine().connect() as conn:
        left = await conn.execute(
            text("SELECT count(*) FROM specialty_starter_services WHERE specialty_id = :i"),
            {"i": sid},
        )
    assert left.scalar_one() == 0


async def test_delete_in_use_specialty_returns_409(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # staff.specialty_id arrives in Task 4, which must make specialty_in_use real.
    from app.repositories.masters import MasterRepository

    async def in_use(self: MasterRepository, specialty_id: uuid.UUID) -> bool:
        return True

    await register(client, "a@example.com", "Alpha")
    sid = (await client.post(SP, json=_body("Mine"))).json()["id"]
    monkeypatch.setattr(MasterRepository, "specialty_in_use", in_use)
    assert (await client.delete(f"{SP}/{sid}")).status_code == 409
    assert "Mine" in [s["name"] for s in (await client.get(SP)).json()]


async def test_specialty_in_use_contract(client: AsyncClient) -> None:
    from app.repositories.masters import MasterRepository

    async with AsyncSession(get_engine()) as db:
        assert await MasterRepository(db).specialty_in_use(uuid.uuid4()) is False


async def test_qualifications_create_collide_delete(client_factory: ClientFactory) -> None:
    await _shared("qualifications", "BZ")
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    made = await a.post(QU, json={"name": "Dip Foo", "field": "Foo"})
    assert made.status_code == 201, made.text
    for variant in ("bz", " BZ ", "dip foo", "DIP FOO "):
        assert (await a.post(QU, json={"name": variant})).status_code == 409, variant
    assert (await b.post(QU, json={"name": "Dip Foo"})).status_code == 201
    assert (await a.delete(f"{QU}/{made.json()['id']}")).status_code == 204
    assert (await a.delete(f"{QU}/{made.json()['id']}")).status_code == 404


async def test_only_owner_and_clinic_admin_may_write(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = client_factory()
    await make_salon(owner)
    await verify_email(owner, outbox, "owner@example.com")
    sid = (await owner.post(SP, json=_body("Mine"))).json()["id"]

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

    admin = await join("admin@example.com", "clinic_admin")
    assert (await admin.post(SP, json=_body("By Admin"))).status_code == 201
    assert (await admin.post(QU, json={"name": "By Admin Q"})).status_code == 201
    for email, role in (
        ("r@example.com", "receptionist"),
        ("d@example.com", "doctor"),
        ("m@example.com", "branch_admin"),
    ):
        member = await join(email, role)
        assert (await member.post(SP, json=_body("Nope"))).status_code == 403, role
        assert (await member.patch(f"{SP}/{sid}", json={"name": "N"})).status_code == 403, role
        assert (await member.delete(f"{SP}/{sid}")).status_code == 403, role
        assert (await member.post(QU, json={"name": "Nope"})).status_code == 403, role


async def _race(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.repositories.masters import MasterRepository

    async def free(self: MasterRepository, *args: object, **kwargs: object) -> bool:
        return False

    monkeypatch.setattr(MasterRepository, "name_taken", free)


async def test_lost_race_on_specialty_create_is_409(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await register(client, "a@example.com", "Alpha")
    assert (await client.post(SP, json=_body("Mine"))).status_code == 201
    await _race(monkeypatch)
    lost = await client.post(SP, json=_body("MINE"))
    assert lost.status_code == 409
    assert lost.json()["error"]["code"] == "name_taken"


async def test_lost_race_on_specialty_rename_is_409(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await register(client, "a@example.com", "Alpha")
    await client.post(SP, json=_body("Mine"))
    other = (await client.post(SP, json=_body("Other"))).json()["id"]
    await _race(monkeypatch)
    lost = await client.patch(f"{SP}/{other}", json={"name": "mine"})
    assert lost.status_code == 409
    assert lost.json()["error"]["code"] == "name_taken"


async def test_lost_race_on_qualification_create_is_409(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await register(client, "a@example.com", "Alpha")
    assert (await client.post(QU, json={"name": "Dip"})).status_code == 201
    await _race(monkeypatch)
    lost = await client.post(QU, json={"name": "DIP"})
    assert lost.status_code == 409
    assert lost.json()["error"]["code"] == "name_taken"
