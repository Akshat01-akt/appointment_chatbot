"""Appointment reminders: the morning of the day, halfway to the visit, and at the start time.

Each reminder goes to the patient (if they agreed to be contacted) and to the doctor. A row in
`appointment_reminders` is claimed before sending, so the job can run every minute and never repeat.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.integrations.messaging.email import EmailMessage, get_email_sender
from app.models.booking import Appointment, AppointmentReminder, AppointmentStatus, Customer
from app.models.location import Location
from app.models.organization import Organization
from app.models.scheduling import Service, Staff
from app.services.notifications import _clock

log = structlog.get_logger()

Kind = Literal["morning", "midway", "start"]

MORNING_HOUR = 8
# No morning reminder when the visit is less than this long after it (it would crowd the others).
MIN_MORNING_GAP = timedelta(hours=1)
# A reminder missed for longer than this (worker down) is dropped rather than sent late.
GRACE = timedelta(minutes=15)

_HEADLINE = {
    "morning": "Today: your appointment",
    "midway": "Coming up: your appointment",
    "start": "Your appointment is starting now",
}


@dataclass(frozen=True)
class Due:
    kind: Kind
    at: datetime


def reminder_times(start_at: datetime, timezone: str) -> list[Due]:
    """When each reminder is due. The morning one is 08:00 clinic time on the appointment's day."""
    tz = ZoneInfo(timezone)
    local = start_at.astimezone(tz)
    morning = datetime.combine(local.date(), time(MORNING_HOUR), tzinfo=tz).astimezone(UTC)
    start = start_at.astimezone(UTC)
    if start - morning < MIN_MORNING_GAP:
        return [Due("start", start)]
    return [
        Due("morning", morning),
        Due("midway", morning + (start - morning) / 2),
        Due("start", start),
    ]


async def send_due_reminders(db: AsyncSession, now: datetime | None = None) -> int:
    """Send every reminder that is due. Returns how many emails went out."""
    now = now or datetime.now(UTC)
    # The morning reminder can be up to a day before the visit.
    rows = (
        await db.execute(
            select(Appointment, Organization)
            .join(Organization, Organization.id == Appointment.organization_id)
            .where(
                Appointment.status == AppointmentStatus.CONFIRMED,
                Appointment.start_at > now - GRACE,
                Appointment.start_at <= now + timedelta(days=1),
            )
        )
    ).all()
    sent = 0
    for appointment, org in rows:
        for due in reminder_times(appointment.start_at, org.timezone):
            if due.at <= now < due.at + GRACE:
                sent += await _send(db, appointment, org, due.kind)
    return sent


async def _claim(
    db: AsyncSession, appointment: Appointment, kind: Kind, recipient: str
) -> uuid.UUID | None:
    result = await db.execute(
        insert(AppointmentReminder)
        .values(
            organization_id=appointment.organization_id,
            appointment_id=appointment.id,
            kind=kind,
            recipient=recipient,
            for_start_at=appointment.start_at,
        )
        .on_conflict_do_nothing(constraint="uq_appointment_reminders_once")
        .returning(AppointmentReminder.id)
    )
    claimed = result.scalar_one_or_none()
    await db.commit()
    return claimed


async def _send(db: AsyncSession, appointment: Appointment, org: Organization, kind: Kind) -> int:
    customer = await db.get(Customer, appointment.customer_id)
    service = await db.get(Service, appointment.service_id)
    staff = await db.get(Staff, appointment.staff_id)
    branch = await db.get(Location, appointment.location_id)
    if customer is None or service is None or staff is None:
        return 0
    when = _clock(appointment.start_at.astimezone(ZoneInfo(org.timezone)))
    where = (
        f"\nWhere: {branch.name}" + (f", {branch.address}" if branch.address else "")
        if branch
        else ""
    )
    manage = f"{get_settings().web_base_url.rstrip('/')}/book/{org.slug}/appointments"
    subject = f"{_HEADLINE[kind]} - {org.name}"
    details = f"{service.name} with {staff.name}\nWhen: {when}{where}"

    recipients: list[tuple[str, EmailMessage]] = []
    # Patients are only contacted if they agreed and we have an address.
    if customer.email and customer.consent_given_at is not None:
        body = (
            f"Hi {customer.name},\n\n{_HEADLINE[kind]}.\n\n{details}\n\n"
            f"See, move or cancel it: {manage}\n\n{org.name}"
        )
        recipients.append(
            (
                "patient",
                EmailMessage(
                    to=customer.email,
                    subject=subject,
                    body=body,
                    organization_id=org.id,
                ),
            )
        )
    if staff.email and staff.is_active:
        body = (
            f"Hi {staff.name},\n\n{_HEADLINE[kind]}.\n\n"
            f"Patient: {customer.name}\n{details}\n\n{org.name}"
        )
        recipients.append(
            (
                "doctor",
                EmailMessage(to=staff.email, subject=subject, body=body, organization_id=org.id),
            )
        )

    sent = 0
    for recipient, message in recipients:
        claimed = await _claim(db, appointment, kind, recipient)
        if claimed is None:
            continue
        try:
            await get_email_sender().send(message)
            sent += 1
        except Exception:  # noqa: BLE001 - release the claim so the next run retries within the grace window
            log.exception("reminder_email_failed", appointment_id=str(appointment.id), kind=kind)
            await db.execute(delete(AppointmentReminder).where(AppointmentReminder.id == claimed))
            await db.commit()
    return sent
