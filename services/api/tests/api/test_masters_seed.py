import asyncio
import subprocess
import sys
from collections import Counter
from pathlib import Path

from sqlalchemy import text

from app.db.session import get_engine
from app.seed.specialties_v1 import QUALIFICATIONS, SPECIALTIES, delete_seed, insert_seed

SLUGS = {
    "general-physician",
    "dentist",
    "dermatologist",
    "pediatrician",
    "gynecologist",
    "orthopedist",
    "ent",
    "eye-doctor",
    "cardiologist",
    "physiotherapist",
}
REQUIRED_QUALIFICATIONS = {
    "MBBS",
    "BDS",
    "MD",
    "MS",
    "DNB",
    "MDS",
    "DGO",
    "DCH",
    "DM",
    "MCh",
    "BPT",
    "MPT",
    "DOMS",
    "DLO",
}


def test_exactly_ten_expected_specialties() -> None:
    assert len(SPECIALTIES) == 10
    assert {s["slug"] for s in SPECIALTIES} == SLUGS


def test_each_specialty_is_fully_populated() -> None:
    for s in SPECIALTIES:
        assert 4 <= len(s["services"]) <= 6, s["slug"]
        assert len(s["keywords"]) >= 10, s["slug"]
        assert len(s["symptoms"]) >= 10, s["slug"]
        assert 4 <= len(s["intake_questions"]) <= 6, s["slug"]
        assert len(s["wording_notes"]) > 100, s["slug"]
        for name, description, minutes in s["services"]:
            assert name and description and 5 <= minutes <= 90, (s["slug"], name)


def test_no_keyword_shared_between_specialties() -> None:
    counts = Counter(k.lower() for s in SPECIALTIES for k in set(s["keywords"]))
    assert [k for k, n in counts.items() if n > 1] == []
    for s in SPECIALTIES:
        assert len(set(s["keywords"])) == len(s["keywords"]), s["slug"]


def test_required_qualifications_present() -> None:
    assert {name for name, _ in QUALIFICATIONS} >= REQUIRED_QUALIFICATIONS


async def _counts() -> tuple[int, int, int]:
    async with get_engine().connect() as conn:
        row = (
            await conn.execute(
                text(
                    "SELECT (SELECT count(*) FROM specialties WHERE organization_id IS NULL), "
                    "(SELECT count(*) FROM specialty_starter_services), "
                    "(SELECT count(*) FROM qualifications WHERE organization_id IS NULL)"
                )
            )
        ).one()
    return row[0], row[1], row[2]


async def test_insert_seed_is_idempotent_and_complete(client: object) -> None:
    expected_services = sum(len(s["services"]) for s in SPECIALTIES)
    async with get_engine().begin() as conn:
        await conn.run_sync(insert_seed)
    first = await _counts()
    assert first == (10, expected_services, len(QUALIFICATIONS))
    async with get_engine().begin() as conn:
        await conn.run_sync(insert_seed)
    assert await _counts() == first


async def test_seeded_rows_match_data_and_delete_leaves_other_rows(client: object) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO specialties (id, organization_id, name, slug) "
                "VALUES (gen_random_uuid(), NULL, 'Custom Shared', 'custom-shared')"
            )
        )
        await conn.run_sync(insert_seed)
    async with get_engine().connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT slug, array_length(keywords, 1), jsonb_array_length(intake_questions) "
                    "FROM specialties WHERE slug <> 'custom-shared'"
                )
            )
        ).all()
    assert {r[0] for r in rows} == SLUGS
    assert all(r[1] >= 10 and r[2] >= 4 for r in rows)
    async with get_engine().begin() as conn:
        await conn.run_sync(delete_seed)
    async with get_engine().connect() as conn:
        left = (await conn.execute(text("SELECT slug FROM specialties"))).scalars().all()
        services = (
            await conn.execute(text("SELECT count(*) FROM specialty_starter_services"))
        ).scalar_one()
    assert left == ["custom-shared"]
    assert services == 0


def _alembic(*args: str) -> None:
    api_dir = Path(__file__).resolve().parents[2]
    subprocess.run(  # noqa: S603 - fixed argv, no user input
        [sys.executable, "-m", "alembic", *args],
        cwd=api_dir,
        check=True,
        capture_output=True,
        text=True,
    )


async def test_migration_0014_round_trip(client: object) -> None:
    # Fixtures truncate tables, so run the real migration and assert in this test.
    try:
        await asyncio.to_thread(_alembic, "downgrade", "0013")
        assert await _counts() == (0, 0, 0)
    finally:
        await asyncio.to_thread(_alembic, "upgrade", "head")
    expected_services = {s["slug"]: len(s["services"]) for s in SPECIALTIES}
    async with get_engine().connect() as conn:
        rows = (
            await conn.execute(
                text(
                    "SELECT s.slug, count(x.id) FROM specialties s "
                    "LEFT JOIN specialty_starter_services x ON x.specialty_id = s.id "
                    "WHERE s.organization_id IS NULL GROUP BY s.slug"
                )
            )
        ).all()
        names = (
            (
                await conn.execute(
                    text("SELECT name FROM qualifications WHERE organization_id IS NULL")
                )
            )
            .scalars()
            .all()
        )
    assert {r[0]: r[1] for r in rows} == expected_services
    assert all(4 <= n <= 6 for n in expected_services.values())
    assert set(names) >= REQUIRED_QUALIFICATIONS
