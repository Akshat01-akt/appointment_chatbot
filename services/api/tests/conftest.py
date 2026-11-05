import os

# Must be set before the app (and its cached settings) is imported.
os.environ["ENVIRONMENT"] = "test"
os.environ.setdefault(
    "DATABASE_URL", "postgresql://receptionist:change-me@localhost:5434/ai_receptionist_test"
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6381/15")  # db 15 is flushed per test
os.environ["EMAIL_BACKEND"] = "memory"
os.environ["SMS_BACKEND"] = "memory"
os.environ["PUSH_BACKEND"] = "memory"
os.environ["WEB_BASE_URL"] = "http://localhost:3000"
os.environ["VOICE_WEBHOOK_SECRET"] = "test-voice-secret"
os.environ["EXOTEL_STREAM_KEY"] = "exotel-key"
os.environ["EXOTEL_STREAM_TOKEN"] = "exotel-token"

import subprocess  # noqa: E402
import sys  # noqa: E402
from collections.abc import AsyncIterator, Callable  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from redis.asyncio import Redis  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.ai.providers.factory import set_llm_override  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import get_engine  # noqa: E402
from app.integrations.messaging.email import (  # noqa: E402
    EmailMessage,
    InMemoryEmailSender,
    get_email_sender,
)
from app.integrations.messaging.push import (  # noqa: E402
    InMemoryPushSender,
    PushMessage,
    get_push_sender,
)
from app.integrations.messaging.sms import (  # noqa: E402
    InMemorySmsSender,
    SmsMessage,
    get_sms_sender,
)
from app.main import create_app  # noqa: E402

API_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> None:
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=API_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.fixture
async def clean_state() -> None:
    tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
    async with get_engine().begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    redis = Redis.from_url(str(get_settings().redis_url))
    await redis.flushdb()
    await redis.aclose()
    sender = get_email_sender()
    assert isinstance(sender, InMemoryEmailSender)
    sender.outbox.clear()
    texts = get_sms_sender()
    assert isinstance(texts, InMemorySmsSender)
    texts.outbox.clear()
    pushes = get_push_sender()
    assert isinstance(pushes, InMemoryPushSender)
    pushes.outbox.clear()
    pushes.dead_tokens.clear()
    set_llm_override(None)


@pytest.fixture
def outbox() -> list[EmailMessage]:
    sender = get_email_sender()
    assert isinstance(sender, InMemoryEmailSender)
    return sender.outbox


@pytest.fixture
def sms_outbox() -> list[SmsMessage]:
    sender = get_sms_sender()
    assert isinstance(sender, InMemorySmsSender)
    return sender.outbox


@pytest.fixture
def push_sender() -> InMemoryPushSender:
    sender = get_push_sender()
    assert isinstance(sender, InMemoryPushSender)
    return sender


@pytest.fixture
def push_outbox(push_sender: InMemoryPushSender) -> list[PushMessage]:
    return push_sender.outbox


@pytest.fixture
async def client_factory(clean_state: None) -> AsyncIterator[Callable[[], AsyncClient]]:
    """Each client has its own cookie jar, so two users can act side by side."""
    app = create_app()
    clients: list[AsyncClient] = []

    def make() -> AsyncClient:
        c = AsyncClient(transport=ASGITransport(app=app), base_url="http://test")
        clients.append(c)
        return c

    yield make
    for c in clients:
        await c.aclose()


@pytest.fixture
async def client(client_factory: Callable[[], AsyncClient]) -> AsyncClient:
    return client_factory()
