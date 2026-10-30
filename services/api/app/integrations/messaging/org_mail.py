"""Mail sent from a clinic's own account.

`RoutingEmailSender` sends a clinic's mail through its saved SMTP account and falls back to the
platform sender if that fails, so a wrong password never loses a confirmation or locks staff out.
"""

import asyncio
import ipaddress
import smtplib
import socket
from dataclasses import replace
from datetime import UTC, datetime
from email.utils import formataddr
from typing import Literal

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.secrets import UnreadableSecret, decrypt
from app.db.session import get_session
from app.integrations.messaging.email import EmailMessage, EmailSender, SmtpEmailSender
from app.models.organization import OrganizationMailSettings

log = structlog.get_logger()

Security = Literal["starttls", "ssl"]

# Providers where only the account is needed; the server settings are fixed here, never client-set.
PRESETS: dict[str, tuple[str, int, Security]] = {
    "gmail": ("smtp.gmail.com", 587, "starttls"),
    "outlook": ("smtp.office365.com", 587, "starttls"),
}
ALLOWED_PORTS = frozenset({25, 465, 587, 2525})


async def check_target(host: str, port: int) -> None:
    """Refuse mail servers that are not on the public internet (a clinic must not aim us inward)."""
    if port not in ALLOWED_PORTS:
        raise AppError(422, "invalid_mail_server", "Use port 25, 465, 587 or 2525.")
    if get_settings().environment in ("local", "test"):
        return  # development uses Mailpit on the local network
    try:
        found = await asyncio.get_running_loop().getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise AppError(422, "invalid_mail_server", "That mail server name was not found.") from exc
    if not found or not all(ipaddress.ip_address(f[4][0]).is_global for f in found):
        raise AppError(
            422, "invalid_mail_server", "That mail server is not reachable on the public internet."
        )


def build_sender(row: OrganizationMailSettings) -> EmailSender:
    try:
        password = decrypt(row.password_encrypted)
    except UnreadableSecret as exc:
        raise PermissionError("unreadable_password") from exc
    return SmtpEmailSender(
        row.smtp_host,
        row.smtp_port,
        formataddr((row.from_name or "", row.from_email)),
        row.username,
        password,
        row.smtp_security,  # type: ignore[arg-type]
    )


def explain(exc: Exception) -> str:
    """A fixed, safe sentence for the Settings page. Never the raw server text."""
    if isinstance(exc, PermissionError):
        return "The saved password can no longer be read. Enter it again."
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return "The mail server rejected the email or password. Gmail needs an app password."
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return "The mail server refused the sender address. Use the address you log in with."
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return "The mail server refused the recipient address."
    if isinstance(exc, AppError):
        return exc.message
    # SMTPException is itself an OSError, so the specific cases must come before the general ones.
    if isinstance(exc, smtplib.SMTPServerDisconnected | smtplib.SMTPConnectError):
        return "Could not connect to the mail server."
    if isinstance(exc, smtplib.SMTPException):
        return "The mail server returned an error."
    return "Could not connect to the mail server."


async def record(db: AsyncSession, row: OrganizationMailSettings, error: str | None) -> None:
    row.last_status = "failed" if error else "ok"
    row.last_error = error
    row.last_checked_at = datetime.now(UTC)
    await db.commit()


async def send_with(db: AsyncSession, row: OrganizationMailSettings, message: EmailMessage) -> None:
    """Send through the clinic's account only (no fallback) and record how it went."""
    try:
        await check_target(row.smtp_host, row.smtp_port)
        await build_sender(row).send(message)
    except Exception as exc:
        await record(db, row, explain(exc))
        raise
    await record(db, row, None)


class RoutingEmailSender:
    def __init__(self, platform: EmailSender) -> None:
        self._platform = platform

    async def send(self, message: EmailMessage) -> None:
        if message.organization_id is not None:
            async for db in get_session():
                row = (
                    await db.execute(
                        select(OrganizationMailSettings).where(
                            OrganizationMailSettings.organization_id == message.organization_id,
                            OrganizationMailSettings.is_enabled.is_(True),
                        )
                    )
                ).scalar_one_or_none()
                if row is None:
                    break
                try:
                    await send_with(db, row, message)
                    return
                except Exception:  # noqa: BLE001 - fall back to the platform sender below
                    log.warning(
                        "clinic_mail_failed_using_platform", org_id=str(row.organization_id)
                    )
        await self._platform.send(replace(message, organization_id=None))
