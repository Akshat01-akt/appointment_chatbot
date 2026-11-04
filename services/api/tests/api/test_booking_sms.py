import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_engine
from app.integrations.messaging.email import EmailMessage
from app.integrations.messaging.sms import InMemorySmsSender, SmsMessage, get_sms_sender
from app.models.booking import Appointment, Customer
from app.services.notifications import Kind, notify_appointment
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start
from tests.portal_helpers import PATIENT, patient_url, sign_in, visit


@pytest.fixture
async def booked(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> tuple[Clinic, uuid.UUID]:
    clinic = await build_dental_clinic(client_factory())
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    day = days_until(TUESDAY)
    r = await patient.post(
        patient_url(clinic.slug), json=visit(clinic, "root_canal", local_start(day, 12), "shah")
    )
    assert r.status_code == 201
    return clinic, uuid.UUID(r.json()["id"])


async def notify(
    appointment_id: uuid.UUID,
    kind: Kind = "booked",
    *,
    phone: str | None = "98765 43210",
    email: str | None = PATIENT,
    consent: bool = True,
) -> None:
    async with AsyncSession(get_engine(), expire_on_commit=False) as db:
        appointment = (
            await db.execute(select(Appointment).where(Appointment.id == appointment_id))
        ).scalar_one()
        customer = await db.get(Customer, appointment.customer_id)
        assert customer is not None
        customer.phone, customer.email = phone, email
        customer.consent_given_at = datetime.now(UTC) if consent else None
        await db.flush()
        await notify_appointment(db, appointment, kind)


async def test_a_patient_with_only_a_phone_number_gets_a_text(
    booked: tuple[Clinic, uuid.UUID], sms_outbox: list[SmsMessage], outbox: list[EmailMessage]
) -> None:
    _, appointment = booked
    outbox.clear()
    await notify(appointment, email=None)
    [text] = sms_outbox
    assert text.to == "+919876543210"
    assert "Smile Dental Clinic" in text.body and "12:00 PM" in text.body
    assert outbox == []


async def test_a_patient_with_both_gets_the_email_and_the_text(
    booked: tuple[Clinic, uuid.UUID], sms_outbox: list[SmsMessage], outbox: list[EmailMessage]
) -> None:
    _, appointment = booked
    outbox.clear()
    await notify(appointment)
    assert len(sms_outbox) == 1 and len(outbox) == 1


async def test_the_text_does_not_say_which_doctor_or_treatment(
    booked: tuple[Clinic, uuid.UUID], sms_outbox: list[SmsMessage]
) -> None:
    clinic, appointment = booked
    await notify(appointment)
    body = sms_outbox[0].body
    assert "Shah" not in body and "Root Canal" not in body
    assert f"/book/{clinic.slug}/appointments" in body


async def test_reschedule_and_cancel_texts_say_what_happened(
    booked: tuple[Clinic, uuid.UUID], sms_outbox: list[SmsMessage]
) -> None:
    _, appointment = booked
    await notify(appointment, "rescheduled")
    await notify(appointment, "cancelled")
    assert "moved" in sms_outbox[0].body.lower()
    assert "cancelled" in sms_outbox[1].body.lower()


@pytest.mark.parametrize(
    ("phone", "consent"),
    [(None, True), ("12345", True), ("call me", True), ("98765 43210", False)],
)
async def test_no_text_without_a_usable_number_and_consent(
    booked: tuple[Clinic, uuid.UUID],
    sms_outbox: list[SmsMessage],
    phone: str | None,
    consent: bool,
) -> None:
    _, appointment = booked
    await notify(appointment, phone=phone, consent=consent)
    assert sms_outbox == []


async def test_a_failing_gateway_does_not_fail_the_booking_or_the_email(
    booked: tuple[Clinic, uuid.UUID],
    outbox: list[EmailMessage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, appointment = booked
    sender = get_sms_sender()
    assert isinstance(sender, InMemorySmsSender)

    async def broken(message: SmsMessage) -> None:
        raise ConnectionError("phone offline")

    monkeypatch.setattr(sender, "send", broken)
    outbox.clear()
    await notify(appointment)  # must not raise
    assert len(outbox) == 1


async def test_nothing_is_sent_once_the_free_allowance_is_used(
    booked: tuple[Clinic, uuid.UUID],
    sms_outbox: list[SmsMessage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, appointment = booked
    monkeypatch.setattr(get_settings(), "sms_daily_limit", 1)
    await notify(appointment)
    await notify(appointment, "cancelled")
    assert len(sms_outbox) == 1
