import smtplib
from typing import Any

import pytest
from pydantic import SecretStr, ValidationError

from app.core.config import Settings
from app.integrations.messaging.email import EmailMessage, SmtpEmailSender

DB = "postgresql://u:p@localhost:5432/db"
REDIS = "redis://localhost:6379/0"
MESSAGE = EmailMessage(to="patient@example.com", subject="Your code", body="123456")


class FakeSmtp:
    """Stands in for smtplib.SMTP and SMTP_SSL and records what the sender did."""

    calls: list[tuple[str, Any]] = []

    def __init__(self, host: str, port: int, timeout: float) -> None:
        self.calls.append((type(self).__name__, (host, port)))

    def __enter__(self) -> "FakeSmtp":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def starttls(self, **_: object) -> None:
        self.calls.append(("starttls", None))

    def login(self, user: str, password: str) -> None:
        self.calls.append(("login", (user, password)))

    def send_message(self, mime: Any) -> None:
        self.calls.append(("send", (mime["To"], mime["From"], mime["Subject"])))


class FakeSmtpSsl(FakeSmtp):
    pass


@pytest.fixture
def smtp(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, Any]]:
    FakeSmtp.calls = []
    monkeypatch.setattr(smtplib, "SMTP", FakeSmtp)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSmtpSsl)
    return FakeSmtp.calls


def sender(**options: Any) -> SmtpEmailSender:
    return SmtpEmailSender("smtp.resend.com", 587, "Clinic <no-reply@mail.example.com>", **options)


async def test_starttls_then_login_then_send(smtp: list[tuple[str, Any]]) -> None:
    await sender(username="resend", password="re_key", security="starttls").send(MESSAGE)
    assert [name for name, _ in smtp] == ["FakeSmtp", "starttls", "login", "send"]
    assert ("login", ("resend", "re_key")) in smtp
    assert smtp[-1] == (
        "send",
        ("patient@example.com", "Clinic <no-reply@mail.example.com>", "Your code"),
    )


async def test_ssl_connects_encrypted_and_logs_in(smtp: list[tuple[str, Any]]) -> None:
    await sender(username="resend", password="re_key", security="ssl").send(MESSAGE)
    assert [name for name, _ in smtp] == ["FakeSmtpSsl", "login", "send"]


async def test_plain_local_server_needs_no_login(smtp: list[tuple[str, Any]]) -> None:
    await sender().send(MESSAGE)
    assert [name for name, _ in smtp] == ["FakeSmtp", "send"]


def test_login_over_an_unencrypted_connection_is_refused() -> None:
    with pytest.raises(ValidationError, match="smtp_security"):
        Settings(
            database_url=DB, redis_url=REDIS, smtp_username="resend", smtp_password=SecretStr("k")
        )


def test_login_with_encryption_is_accepted() -> None:
    s = Settings(
        database_url=DB,
        redis_url=REDIS,
        smtp_username="resend",
        smtp_password=SecretStr("k"),
        smtp_security="starttls",
    )
    assert s.smtp_security == "starttls"
