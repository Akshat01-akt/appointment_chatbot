import re
from collections.abc import Callable
from typing import Any

from httpx import AsyncClient

from app.integrations.messaging.email import EmailMessage

ClientFactory = Callable[[], AsyncClient]
Outbox = list[EmailMessage]

PASSWORD = "correct horse battery staple"


async def register(
    client: AsyncClient, email: str, organization_name: str | None = None, **extra: Any
) -> dict[str, Any]:
    payload: dict[str, Any] = {"email": email, "password": PASSWORD, "full_name": "Test User"}
    if organization_name:
        payload["organization_name"] = organization_name
    payload.update(extra)
    response = await client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def token_from(outbox: list[EmailMessage], to: str, subject_contains: str) -> str:
    for message in reversed(outbox):
        if message.to == to and subject_contains in message.subject:
            match = re.search(r"token=([\w-]+)", message.body)
            assert match, message.body
            return match.group(1)
    raise AssertionError(f"no email to {to} matching {subject_contains!r}")


def code_from(outbox: list[EmailMessage], to: str, subject_contains: str) -> str:
    """The 6-digit code in the newest email to `to` whose subject contains the text."""
    for message in reversed(outbox):
        if message.to == to and subject_contains in message.subject:
            match = re.search(r"\b(\d{6})\b", message.body)
            assert match, message.body
            return match.group(1)
    raise AssertionError(f"no email to {to} matching {subject_contains!r}")


async def verify_email(client: AsyncClient, outbox: list[EmailMessage], email: str) -> None:
    code = code_from(outbox, email, "Verify")
    response = await client.post("/api/v1/auth/verify-email", json={"email": email, "code": code})
    assert response.status_code == 204, response.text


# --------------------------------------------------------------------------- scheduling helpers
from dataclasses import dataclass  # noqa: E402
from datetime import UTC, datetime, time, timedelta  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

KOLKATA = ZoneInfo("Asia/Kolkata")


def local_start(days_ahead: int, hour: int, minute: int = 0) -> datetime:
    """A future local (Asia/Kolkata) wall-clock time as an aware UTC datetime."""
    day = datetime.now(KOLKATA).date() + timedelta(days=days_ahead)
    return datetime.combine(day, time(hour, minute), tzinfo=KOLKATA).astimezone(UTC)


def local_day(days_ahead: int) -> str:
    return (datetime.now(KOLKATA).date() + timedelta(days=days_ahead)).isoformat()


def iso(moment: datetime) -> str:
    return moment.isoformat()


@dataclass
class Salon:
    client: AsyncClient
    service_id: str
    staff_id: str
    org_id: str

    def booking(self, start: datetime, **overrides: Any) -> dict[str, Any]:
        body: dict[str, Any] = {
            "service_id": self.service_id,
            "start_at": iso(start),
            "customer": {"name": "Priya Nair", "email": "priya@example.com", "consent": True},
        }
        body.update(overrides)
        return body


EVERY_DAY_9_TO_17 = [
    {"weekday": d, "start_time": "09:00:00", "end_time": "17:00:00"} for d in range(7)
]


async def make_salon(
    client: AsyncClient,
    email: str = "owner@example.com",
    org: str = "Alpha Salon",
    **service: Any,
) -> Salon:
    """Register an owner, then create one service and one staff member working 9-17 every day."""
    await register(client, email, org, timezone="Asia/Kolkata")
    body = {"name": "Haircut", "duration_minutes": 30, "lead_time_minutes": 60, **service}
    created = await client.post("/api/v1/services", json=body)
    assert created.status_code == 201, created.text
    service_id = created.json()["id"]
    staff = await client.post(
        "/api/v1/staff", json={"name": "Meera Shah", "service_ids": [service_id]}
    )
    assert staff.status_code == 201, staff.text
    staff_id = staff.json()["id"]
    hours = await client.put(
        f"/api/v1/staff/{staff_id}/availability", json={"rules": EVERY_DAY_9_TO_17}
    )
    assert hours.status_code == 200, hours.text
    org_id = (await client.get("/api/v1/organizations/me")).json()["id"]
    return Salon(client, service_id, staff_id, org_id)


async def add_staff(salon: Salon, name: str) -> str:
    staff = await salon.client.post(
        "/api/v1/staff", json={"name": name, "service_ids": [salon.service_id]}
    )
    assert staff.status_code == 201, staff.text
    staff_id: str = staff.json()["id"]
    hours = await salon.client.put(
        f"/api/v1/staff/{staff_id}/availability", json={"rules": EVERY_DAY_9_TO_17}
    )
    assert hours.status_code == 200
    return staff_id
