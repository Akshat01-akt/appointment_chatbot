import re

import pytest

from app.integrations.messaging.email import EmailMessage, InMemoryEmailSender, get_email_sender
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start
from tests.portal_helpers import PATIENT, execute, patient_url, sign_in, visit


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


async def book(clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]) -> str:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    r = await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "root_canal", local_start(days_until(TUESDAY), 12), "shah"),
    )
    assert r.status_code == 201, r.text
    return str(r.json()["id"])


async def test_the_default_confirmation_has_a_reference_the_details_and_a_rich_version(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    appointment_id = await book(clinic, client_factory, outbox)
    [mail] = mails(outbox, "confirmed")
    reference = re.search(r"Appointment ID: ([0-9A-F]{4}-[0-9A-F]{4})", mail.body)
    assert reference, mail.body
    assert reference[1].replace("-", "").lower() == appointment_id.replace("-", "")[:8]
    assert "Priya Nair" in mail.body and "Appointment Type: In-person" in mail.body
    assert (
        "Phone:" not in mail.body and "Website" not in mail.body
    )  # nothing set, so no empty lines
    assert mail.html and "<strong>Appointment Details</strong>" in mail.html


async def test_the_clinics_own_confirmation_wording_and_branding_are_used(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    base = "/api/v1/organizations/me"
    await clinic.client.put(
        f"{base}/email-branding",
        json={
            "clinic_name": "Smile Dental",
            "sender_name": "Smile Front Desk",
            "clinic_phone": "555 0199",
        },
    )
    mine = {
        "subject": "Booked: {{service_name}} with {{specialist_name}}",
        "body": "Hi {{patient_name}}, see you {{appointment_date}} at {{appointment_time}}.\nCall {{clinic_phone}}",
    }
    assert (
        await clinic.client.put(f"{base}/email-templates/appointment_confirmation", json=mine)
    ).status_code == 200
    await book(clinic, client_factory, outbox)
    [mail] = [m for m in outbox if m.to == PATIENT and m.subject.startswith("Booked:")]
    assert mail.subject == "Booked: Root Canal Treatment with Dr Vikram Shah"
    assert "Hi Priya Nair, see you" in mail.body and "at 12:00 PM." in mail.body
    assert mail.body.endswith("Call 555 0199")
    assert mail.from_name == "Smile Front Desk"


async def test_the_clinic_address_comes_from_branding_or_else_the_branch(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await execute("UPDATE locations SET address = '12 MG Road, Pune'")
    await book(clinic, client_factory, outbox)
    assert "Clinic Address: 12 MG Road, Pune" in mails(outbox, "confirmed")[0].body

    outbox.clear()
    await clinic.client.put(
        "/api/v1/organizations/me/email-branding", json={"clinic_address": "99 Head Office Rd"}
    )
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "root_canal", local_start(days_until(TUESDAY) + 7, 12), "shah"),
    )
    assert "Clinic Address: 99 Head Office Rd" in mails(outbox, "confirmed")[0].body


async def test_reschedule_and_cancel_emails_keep_their_current_wording(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await clinic.client.put(
        "/api/v1/organizations/me/email-templates/appointment_confirmation",
        json={"subject": "Booked", "body": "Hi {{patient_name}}"},
    )
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    day = days_until(TUESDAY)
    booked = (
        await patient.post(
            patient_url(clinic.slug), json=visit(clinic, "root_canal", local_start(day, 12), "shah")
        )
    ).json()
    await patient.post(patient_url(clinic.slug, f"appointments/{booked['id']}/cancel"), json={})
    [cancelled] = mails(outbox, "cancelled")
    assert cancelled.subject.startswith("Your appointment was cancelled")


async def test_a_patient_name_with_html_cannot_inject_markup_into_the_confirmation(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    start = local_start(days_until(TUESDAY), 12)
    evil = '<img src=x onerror="alert(1)">'
    r = await patient.post(
        patient_url(clinic.slug), json=visit(clinic, "root_canal", start, "shah", name=evil)
    )
    assert r.status_code == 201, r.text
    [mail] = mails(outbox, "confirmed")
    assert mail.html and "<img" not in mail.html
    assert "&lt;img" in mail.html
    assert "\n" not in mail.subject
