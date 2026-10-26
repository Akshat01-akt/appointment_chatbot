import os
import subprocess
import sys
from pathlib import Path

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from app.db.session import dispose_engine, get_engine

pytestmark = pytest.mark.integration

API_ROOT = Path(__file__).resolve().parents[2]


def _alembic(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", *args],
        cwd=API_ROOT,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        check=False,
    )


async def test_ready_reports_database_and_redis_ok(client: AsyncClient) -> None:
    response = await client.get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "redis": "ok"}


async def test_migrations_apply_and_roll_back_cleanly() -> None:
    try:
        await _migrations_round_trip()
    finally:
        # Dropping and recreating extensions changes their type ids; drop pooled connections.
        await dispose_engine()


async def _migrations_round_trip() -> None:
    down = _alembic("downgrade", "base")
    assert down.returncode == 0, down.stderr

    up = _alembic("upgrade", "head")
    assert up.returncode == 0, up.stderr

    async with get_engine().connect() as conn:
        rows = await conn.execute(text("SELECT extname FROM pg_extension"))
        installed = {r[0] for r in rows}
    assert {"btree_gist", "vector"} <= installed

    # Re-running at head is a no-op and the model metadata has no drift.
    check = _alembic("check")
    assert check.returncode == 0, check.stderr

    down_again = _alembic("downgrade", "base")
    assert down_again.returncode == 0, down_again.stderr
    up_again = _alembic("upgrade", "head")
    assert up_again.returncode == 0, up_again.stderr
