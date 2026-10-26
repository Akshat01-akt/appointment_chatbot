import pytest
from pydantic import ValidationError

from app.core.config import Settings

DB = "postgresql://u:p@localhost:5432/db"
REDIS = "redis://localhost:6379/0"


def test_settings_parse_valid_environment() -> None:
    s = Settings(database_url=DB, redis_url=REDIS, environment="production")
    assert s.is_production is True
    assert s.cors_origins == []


def test_settings_reject_missing_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ValidationError):
        Settings(_env_file=None, redis_url=REDIS)


def test_settings_reject_unknown_environment() -> None:
    with pytest.raises(ValidationError):
        Settings(database_url=DB, redis_url=REDIS, environment="dev")
