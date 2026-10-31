import asyncio
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_engine
from app.models.notification import Notification
from app.repositories.notifications import NotificationRepository
from tests.api.test_masters_seed import _alembic
from tests.helpers import ClientFactory, register

N = "/api/v1/notifications"


async def _ids(client: AsyncClient) -> tuple[uuid.UUID, uuid.UUID]:
    me = (await client.get("/api/v1/auth/me")).json()
    return uuid.UUID(me["user"]["id"]), uuid.UUID(me["memberships"][0]["organization_id"])


async def _seed(
    user_id: uuid.UUID, org_id: uuid.UUID, count: int, *, read: int = 0, prefix: str = "n"
) -> list[uuid.UUID]:
    """Insert `count` notifications, oldest first; the oldest `read` of them are read."""
    base = datetime.now(UTC) - timedelta(hours=count)
    rows = [
        Notification(
            organization_id=org_id,
            user_id=user_id,
            kind="appointment_booked",
            title=f"{prefix}{i}",
            body="Body",
            link="/appointments",
            entity_type="appointment",
            created_at=base + timedelta(minutes=i),
            read_at=base if i < read else None,
        )
        for i in range(count)
    ]
    async with AsyncSession(get_engine(), expire_on_commit=False) as db:
        await NotificationRepository(db).add_many(rows)
        await db.commit()
    return [r.id for r in rows]


async def test_list_returns_only_my_rows_newest_first(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    (ua, oa), (ub, ob) = await _ids(a), await _ids(b)
    await _seed(ua, oa, 3, prefix="a")
    await _seed(ub, ob, 2, prefix="b")
    r = await a.get(N)
    assert r.status_code == 200
    body = r.json()
    assert [i["title"] for i in body["items"]] == ["a2", "a1", "a0"]
    assert body["next_cursor"] is None
    assert set(body["items"][0]) == {"id", "kind", "title", "body", "link", "created_at", "read"}
    assert body["items"][0]["read"] is False


async def test_list_is_capped_at_50_with_a_working_cursor(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    uid, oid = await _ids(client)
    await _seed(uid, oid, 55)
    first = (await client.get(N)).json()
    assert len(first["items"]) == 50
    assert first["next_cursor"]
    assert first["items"][0]["title"] == "n54"
    second = (await client.get(N, params={"cursor": first["next_cursor"]})).json()
    assert [i["title"] for i in second["items"]] == [f"n{i}" for i in range(4, -1, -1)]
    assert second["next_cursor"] is None
    capped = (await client.get(N, params={"limit": 500})).json()
    assert len(capped["items"]) == 50


async def test_unread_filter_and_count_cover_everything(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    uid, oid = await _ids(client)
    await _seed(uid, oid, 60, read=5)
    unread = (await client.get(N, params={"unread": "true"})).json()
    assert len(unread["items"]) == 50
    assert all(i["read"] is False for i in unread["items"])
    assert (await client.get(f"{N}/unread-count")).json() == {"count": 55}


async def test_mark_read_sets_read_at_once(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    uid, oid = await _ids(client)
    (nid,) = await _seed(uid, oid, 1)
    assert (await client.post(f"{N}/{nid}/read")).status_code == 204
    async with get_engine().connect() as conn:
        first = (
            await conn.execute(text("SELECT read_at FROM notifications WHERE id = :i"), {"i": nid})
        ).scalar_one()
    assert first is not None
    assert (await client.post(f"{N}/{nid}/read")).status_code == 204
    async with get_engine().connect() as conn:
        second = (
            await conn.execute(text("SELECT read_at FROM notifications WHERE id = :i"), {"i": nid})
        ).scalar_one()
    assert second == first
    assert (await client.get(f"{N}/unread-count")).json() == {"count": 0}
    assert (await client.get(N)).json()["items"][0]["read"] is True


async def test_read_all_marks_only_my_rows(client_factory: ClientFactory) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    (ua, oa), (ub, ob) = await _ids(a), await _ids(b)
    await _seed(ua, oa, 3)
    await _seed(ub, ob, 2)
    r = await a.post(f"{N}/read-all")
    assert r.status_code == 200
    assert r.json() == {"marked": 3}
    assert (await a.get(f"{N}/unread-count")).json() == {"count": 0}
    assert (await b.get(f"{N}/unread-count")).json() == {"count": 2}
    assert (await a.post(f"{N}/read-all")).json() == {"marked": 0}


async def test_other_users_and_other_clinics_ids_are_404(
    client_factory: ClientFactory,
) -> None:
    a, b = client_factory(), client_factory()
    await register(a, "a@example.com", "Alpha")
    await register(b, "b@example.com", "Beta")
    (ua, oa), (ub, ob) = await _ids(a), await _ids(b)
    (theirs,) = await _seed(ub, ob, 1)
    r = await a.post(f"{N}/{theirs}/read")
    assert r.status_code == 404
    assert (await a.post(f"{N}/{uuid.uuid4()}/read")).status_code == 404
    # Same user id but a different clinic's organization id is also not found.
    (cross,) = await _seed(ua, ob, 1)
    assert (await a.post(f"{N}/{cross}/read")).status_code == 404
    assert (await b.get(f"{N}/unread-count")).json() == {"count": 1}
    assert (await a.get(f"{N}/unread-count")).json() == {"count": 0}
    assert oa != ob


async def test_unauthenticated_is_401(client: AsyncClient) -> None:
    for method, url in [
        ("GET", N),
        ("GET", f"{N}/unread-count"),
        ("POST", f"{N}/{uuid.uuid4()}/read"),
        ("POST", f"{N}/read-all"),
    ]:
        r = await client.request(method, url)
        assert r.status_code == 401, (method, url)


async def test_delete_read_older_than_keeps_unread(client: AsyncClient) -> None:
    await register(client, "a@example.com", "Alpha")
    uid, oid = await _ids(client)
    await _seed(uid, oid, 4, read=2)  # two old read, two unread (unread never deleted)
    async with AsyncSession(get_engine(), expire_on_commit=False) as db:
        deleted = await NotificationRepository(db).delete_read_older_than(
            datetime.now(UTC) + timedelta(days=1)
        )
        await db.commit()
    assert deleted == 2
    assert (await client.get(f"{N}/unread-count")).json() == {"count": 2}
    assert len((await client.get(N)).json()["items"]) == 2


async def test_migration_0016_round_trip(client: AsyncClient) -> None:
    async def exists() -> Any:
        async with get_engine().connect() as conn:
            return (
                await conn.execute(text("SELECT to_regclass('public.notifications')"))
            ).scalar_one()

    try:
        await asyncio.to_thread(_alembic, "downgrade", "0015")
        assert await exists() is None
    finally:
        await asyncio.to_thread(_alembic, "upgrade", "head")
    assert await exists() is not None
