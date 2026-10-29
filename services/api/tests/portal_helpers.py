"""Helpers for patient-portal tests: a published clinic, patient sign-in and raw SQL."""

import re
from typing import Any

from httpx import AsyncClient
from sqlalchemy import text

from app.db.session import get_engine
from app.integrations.messaging.email import EmailMessage

PATIENT = "priya@example.com"


async def execute(sql: str, **params: Any) -> None:
    async with get_engine().begin() as conn:
        await conn.execute(text(sql), params)


def code_for(outbox: list[EmailMessage], to: str) -> str:
    """The six-digit code in the newest sign-in email sent to `to`."""
    for message in reversed(outbox):
        if message.to == to and "code" in message.subject.lower():
            match = re.search(r"\b(\d{6})\b", message.body)
            assert match, message.body
            return match.group(1)
    raise AssertionError(f"no sign-in code emailed to {to}")


async def sign_in(
    visitor: AsyncClient, slug: str, outbox: list[EmailMessage], email: str = PATIENT
) -> None:
    sent = await visitor.post(f"/api/v1/public/{slug}/patient/otp", json={"email": email})
    assert sent.status_code == 204, sent.text
    verified = await visitor.post(
        f"/api/v1/public/{slug}/patient/verify",
        json={"email": email, "code": code_for(outbox, email)},
    )
    assert verified.status_code == 200, verified.text


def patient_url(slug: str, path: str = "appointments") -> str:
    return f"/api/v1/public/{slug}/patient/{path}"


def visit(
    clinic: Any, service: str, start: Any, doctor: str | None = None, **extra: Any
) -> dict[str, Any]:
    """The body a patient sends to book through the portal."""
    body: dict[str, Any] = {
        "service_id": clinic.services[service],
        "start_at": start.isoformat(),
        "name": "Priya Nair",
        "consent": True,
    }
    if doctor:
        body["staff_id"] = clinic.doctors[doctor]
    body.update(extra)
    return body
