"""A first-time patient can book with a name and a way to be reached, with no sign-in code.

The code is still needed to see or change visits later.
"""

import pytest

from app.integrations.messaging.email import EmailMessage
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start
from tests.portal_helpers import PATIENT, patient_url, sign_in, visit

GUEST = "appointments/guest"


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


async def test_a_guest_books_with_an_email_and_no_sign_in(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    guest = client_factory()
    start = local_start(days_until(TUESDAY), 12)
    r = await guest.post(
        patient_url(clinic.slug, GUEST),
        json=visit(clinic, "root_canal", start, "shah", email=PATIENT),
    )
    assert r.status_code == 201, r.text
    booked = r.json()
    assert booked["status"] == "confirmed" and booked["doctor_name"] == "Dr Vikram Shah"
    assert [m.subject for m in outbox if m.to == PATIENT] == [
        "Your appointment is confirmed - Smile Dental Clinic"
    ]  # confirmed by email even without a sign-in

    staff_view = (await clinic.client.get("/api/v1/appointments")).json()
    assert [a["customer_email"] for a in staff_view] == [PATIENT]
    # The guest is not signed in, so the visit is not listed for them until they sign in.
    assert (await guest.get(patient_url(clinic.slug))).status_code == 401
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    listed = (await patient.get(patient_url(clinic.slug))).json()
    assert [a["id"] for a in listed] == [booked["id"]]


async def test_a_guest_can_book_with_only_a_phone_number(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    start = local_start(days_until(TUESDAY), 12)
    r = await client_factory().post(
        patient_url(clinic.slug, GUEST),
        json=visit(clinic, "root_canal", start, "shah", phone="+91 99999 00000"),
    )
    assert r.status_code == 201, r.text
    staff_view = (await clinic.client.get("/api/v1/appointments")).json()
    assert [a["customer_email"] for a in staff_view] == [None]


async def test_a_guest_needs_a_way_to_be_reached_and_must_consent(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    start = local_start(days_until(TUESDAY), 12)
    guest = client_factory()
    nobody = await guest.post(
        patient_url(clinic.slug, GUEST), json=visit(clinic, "root_canal", start, "shah")
    )
    assert nobody.status_code == 422
    blank = await guest.post(
        patient_url(clinic.slug, GUEST),
        json=visit(clinic, "root_canal", start, "shah", phone="   "),
    )
    assert blank.status_code == 422
    no_consent = await guest.post(
        patient_url(clinic.slug, GUEST),
        json=visit(clinic, "root_canal", start, "shah", email=PATIENT, consent=False),
    )
    assert no_consent.status_code == 422
    assert (await clinic.client.get("/api/v1/appointments")).json() == []


async def test_a_guest_keeps_the_one_visit_per_day_rule(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    start = local_start(days_until(TUESDAY), 12)
    later = local_start(days_until(TUESDAY), 14)
    guest = client_factory()
    first = await guest.post(
        patient_url(clinic.slug, GUEST),
        json=visit(clinic, "root_canal", start, "shah", email=PATIENT),
    )
    assert first.status_code == 201
    second = await guest.post(
        patient_url(clinic.slug, GUEST),
        json=visit(clinic, "root_canal", later, "shah", email=PATIENT),
    )
    assert second.status_code == 409 and second.json()["error"]["code"] == "one_per_day"


async def test_a_guest_cannot_book_an_unpublished_clinic(client_factory: ClientFactory) -> None:
    owner = client_factory()
    clinic = await build_dental_clinic(owner)
    assert (await owner.post("/api/v1/receptionist/pause")).status_code == 200
    start = local_start(days_until(TUESDAY), 12)
    r = await client_factory().post(
        patient_url(clinic.slug, GUEST),
        json=visit(clinic, "root_canal", start, "shah", email=PATIENT),
    )
    assert r.status_code == 404


async def test_guest_booking_is_rate_limited_per_address(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    start = local_start(days_until(TUESDAY), 12)
    guest = client_factory()
    codes = []
    for i in range(8):
        r = await guest.post(
            patient_url(clinic.slug, GUEST),
            json=visit(clinic, "root_canal", start, "shah", email=f"p{i}@example.com"),
        )
        codes.append(r.status_code)
    assert 429 in codes
    assert codes.index(429) <= 6  # a script cannot fill the calendar in a minute
