import pytest

from app.integrations.messaging.email import EmailMessage, InMemoryEmailSender, get_email_sender
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start
from tests.portal_helpers import PATIENT, patient_url, sign_in, visit


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


def mails(outbox: list[EmailMessage], word: str) -> list[EmailMessage]:
    return [m for m in outbox if m.to == PATIENT and word in m.subject.lower()]


async def test_booking_sends_a_confirmation_with_doctor_time_and_manage_link(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    day = days_until(TUESDAY)
    r = await patient.post(
        patient_url(clinic.slug), json=visit(clinic, "root_canal", local_start(day, 12), "shah")
    )
    assert r.status_code == 201
    [mail] = mails(outbox, "confirmed")
    assert "Dr Vikram Shah" in mail.body and "Root Canal Treatment" in mail.body
    assert "12:00 PM" in mail.body and "Smile Dental Clinic" in mail.body
    assert f"/book/{clinic.slug}/appointments" in mail.body


async def test_reschedule_and_cancel_send_emails(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    day = days_until(TUESDAY)
    booked = (
        await patient.post(
            patient_url(clinic.slug),
            json=visit(clinic, "root_canal", local_start(day, 12), "shah"),
        )
    ).json()
    await patient.post(
        patient_url(clinic.slug, f"appointments/{booked['id']}/reschedule"),
        json={"start_at": local_start(day, 15).isoformat()},
    )
    await patient.post(patient_url(clinic.slug, f"appointments/{booked['id']}/cancel"), json={})
    assert "3:00 PM" in mails(outbox, "rescheduled")[0].body
    assert len(mails(outbox, "cancelled")) == 1


async def test_a_failing_mail_server_does_not_fail_the_booking(
    clinic: Clinic,
    client_factory: ClientFactory,
    outbox: list[EmailMessage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    sender = get_email_sender()
    assert isinstance(sender, InMemoryEmailSender)

    async def broken(message: EmailMessage) -> None:
        raise ConnectionError("smtp down")

    monkeypatch.setattr(sender, "send", broken)
    r = await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "root_canal", local_start(days_until(TUESDAY), 12), "shah"),
    )
    assert r.status_code == 201
    assert len((await clinic.client.get("/api/v1/appointments")).json()) == 1
