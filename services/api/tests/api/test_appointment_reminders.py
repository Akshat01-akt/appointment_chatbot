from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_engine
from app.integrations.messaging.email import EmailMessage
from app.models.scheduling import Staff
from app.services.reminders import send_due_reminders
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start

DOCTOR = "shah"
DOCTOR_EMAIL = "vikram@smile-dental.example"
PATIENT = "priya@example.com"


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


async def run(now: object) -> int:
    async with AsyncSession(get_engine(), expire_on_commit=False) as db:
        return await send_due_reminders(db, now)  # type: ignore[arg-type]


async def set_doctor_email(clinic: Clinic, email: str | None = DOCTOR_EMAIL) -> None:
    async with AsyncSession(get_engine()) as db:
        await db.execute(
            update(Staff).where(Staff.id == clinic.doctors[DOCTOR]).values(email=email)
        )
        await db.commit()


async def book(clinic: Clinic, hour: int = 14, **customer: object) -> dict[str, Any]:
    start = local_start(days_until(TUESDAY), hour)
    body = clinic.booking("root_canal", start, staff_id=clinic.doctors[DOCTOR])
    body["customer"].update(customer)
    r = await clinic.client.post("/api/v1/appointments", json=body)
    assert r.status_code == 201, r.text
    booked: dict[str, Any] = r.json()
    return booked


def reminders(outbox: list[EmailMessage]) -> list[EmailMessage]:
    return [m for m in outbox if "confirmed" not in m.subject.lower()]


async def test_three_reminders_go_to_patient_and_doctor_once(
    clinic: Clinic, outbox: list[EmailMessage]
) -> None:
    await set_doctor_email(clinic)
    await book(clinic, 14)
    start = local_start(days_until(TUESDAY), 14)
    morning, midway = local_start(days_until(TUESDAY), 8), local_start(days_until(TUESDAY), 11)
    outbox.clear()

    assert await run(morning - timedelta(minutes=1)) == 0
    assert await run(morning) == 2
    assert await run(morning + timedelta(minutes=1)) == 0  # not repeated
    assert await run(midway) == 2
    assert await run(start) == 2
    assert await run(start + timedelta(minutes=1)) == 0

    sent = reminders(outbox)
    assert [m.to for m in sent] == [PATIENT, DOCTOR_EMAIL] * 3
    assert sent[0].subject.startswith("Today: your appointment")
    assert sent[2].subject.startswith("Coming up: your appointment")
    assert sent[4].subject.startswith("Your appointment is starting now")
    assert "Dr Vikram Shah" in sent[0].body and "2:00 PM" in sent[0].body
    assert "Priya Nair" in sent[1].body  # the doctor sees who is coming


async def test_patient_without_consent_gets_nothing_but_the_doctor_still_does(
    clinic: Clinic, outbox: list[EmailMessage]
) -> None:
    await set_doctor_email(clinic)
    await book(clinic, 14, consent=False)
    outbox.clear()
    assert await run(local_start(days_until(TUESDAY), 14)) == 1
    assert [m.to for m in outbox] == [DOCTOR_EMAIL]


async def test_cancelled_appointments_get_no_reminders(
    clinic: Clinic, outbox: list[EmailMessage]
) -> None:
    await set_doctor_email(clinic)
    appointment = await book(clinic, 14)
    r = await clinic.client.post(f"/api/v1/appointments/{appointment['id']}/cancel", json={})
    assert r.status_code == 200, r.text
    outbox.clear()
    assert await run(local_start(days_until(TUESDAY), 14)) == 0


async def test_a_moved_appointment_is_reminded_for_its_new_time(
    clinic: Clinic, outbox: list[EmailMessage]
) -> None:
    await set_doctor_email(clinic)
    appointment = await book(clinic, 14)
    await run(local_start(days_until(TUESDAY), 8))
    new_start = local_start(days_until(TUESDAY), 16)
    r = await clinic.client.post(
        f"/api/v1/appointments/{appointment['id']}/reschedule",
        json={"start_at": new_start.isoformat()},
    )
    assert r.status_code == 200, r.text
    outbox.clear()
    assert await run(local_start(days_until(TUESDAY), 8)) == 2  # morning again, for the new time
    assert "4:00 PM" in reminders(outbox)[0].body


async def test_a_missed_reminder_is_dropped_not_sent_late(
    clinic: Clinic, outbox: list[EmailMessage]
) -> None:
    await set_doctor_email(clinic)
    await book(clinic, 14)
    outbox.clear()
    assert await run(local_start(days_until(TUESDAY), 8) + timedelta(minutes=30)) == 0


async def test_a_mail_failure_is_retried_on_the_next_run(
    clinic: Clinic, outbox: list[EmailMessage], monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.integrations.messaging.email import InMemoryEmailSender, get_email_sender

    await set_doctor_email(clinic, None)
    await book(clinic, 14)
    outbox.clear()
    sender = get_email_sender()
    assert isinstance(sender, InMemoryEmailSender)
    real = sender.send

    async def broken(message: EmailMessage) -> None:
        raise ConnectionError("smtp down")

    start = local_start(days_until(TUESDAY), 14)
    monkeypatch.setattr(sender, "send", broken)
    assert await run(start) == 0
    monkeypatch.setattr(sender, "send", real)
    assert await run(start + timedelta(minutes=1)) == 1
    assert [m.to for m in outbox] == [PATIENT]
