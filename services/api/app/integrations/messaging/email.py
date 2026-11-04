import asyncio
import smtplib
import uuid
from dataclasses import dataclass, field
from email.message import EmailMessage as MimeMessage
from email.utils import formataddr, parseaddr
from functools import lru_cache
from typing import Literal, Protocol

from app.core.config import get_settings


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    body: str
    # Set when the mail belongs to a clinic, so it can go out from that clinic's own mail account.
    organization_id: uuid.UUID | None = None
    # A rich version sent alongside `body`, and the name shown as the sender (the address is kept).
    html: str | None = None
    from_name: str | None = None


class EmailSender(Protocol):
    async def send(self, message: EmailMessage) -> None: ...


@dataclass
class InMemoryEmailSender:
    """Records messages instead of sending them. Used by automated tests."""

    outbox: list[EmailMessage] = field(default_factory=list)

    async def send(self, message: EmailMessage) -> None:
        self.outbox.append(message)


class SmtpEmailSender:
    """SMTP delivery: Mailpit locally, or a provider such as Resend with a login and TLS."""

    def __init__(
        self,
        host: str,
        port: int,
        sender: str,
        username: str | None = None,
        password: str | None = None,
        security: Literal["none", "starttls", "ssl"] = "none",
    ) -> None:
        self._host = host
        self._port = port
        self._sender = sender
        self._username = username
        self._password = password
        self._security = security

    def _sender_for(self, message: EmailMessage) -> str:
        if not message.from_name:
            return self._sender
        name = " ".join(message.from_name.split())[:100]  # one line: no header injection
        return formataddr((name, parseaddr(self._sender)[1]))

    def _send_blocking(self, message: EmailMessage) -> None:
        mime = MimeMessage()
        mime["From"] = self._sender_for(message)
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.body)
        if message.html:
            mime.add_alternative(message.html, subtype="html")
        connect = smtplib.SMTP_SSL if self._security == "ssl" else smtplib.SMTP
        with connect(self._host, self._port, timeout=10) as smtp:
            if self._security == "starttls":
                smtp.starttls()
            if self._username and self._password:
                smtp.login(self._username, self._password)
            smtp.send_message(mime)

    async def send(self, message: EmailMessage) -> None:
        await asyncio.to_thread(self._send_blocking, message)


@lru_cache
def get_email_sender() -> EmailSender:
    settings = get_settings()
    if settings.email_backend == "memory":
        return InMemoryEmailSender()
    password = settings.smtp_password.get_secret_value() if settings.smtp_password else None
    from app.integrations.messaging.org_mail import RoutingEmailSender

    return RoutingEmailSender(
        SmtpEmailSender(
            settings.smtp_host,
            settings.smtp_port,
            settings.email_from,
            settings.smtp_username,
            password,
            settings.smtp_security,
        )
    )
