import asyncio

import pytest

from app.integrations.messaging.email import EmailMessage
from tests.api.test_dental_clinic_scenarios import (
    SATURDAY,
    TUESDAY,
    WEDNESDAY,
    days_until,
)
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start
from tests.portal_helpers import PATIENT, execute, patient_url, sign_in, visit


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


async def test_signed_in_patient_books_within_a_doctors_hours(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    start = local_start(days_until(TUESDAY), 12)
    r = await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "root_canal", start, "shah", phone="+91 99999 00000"),
    )
    assert r.status_code == 201, r.text
    booked = r.json()
    assert booked["status"] == "confirmed" and booked["doctor_name"] == "Dr Vikram Shah"
    assert booked["service_name"] == "Root Canal Treatment" and booked["can_change"] is True
    assert booked["service_id"] == clinic.services["root_canal"]  # the page reschedules with these
    assert booked["staff_id"] == clinic.doctors["shah"]

    staff_view = (await clinic.client.get("/api/v1/appointments")).json()
    assert [(a["customer_email"], a["staff_name"]) for a in staff_view] == [
        (PATIENT, "Dr Vikram Shah")
    ]
    listed = (await patient.get(patient_url(clinic.slug))).json()
    assert [a["id"] for a in listed] == [booked["id"]]


async def test_booking_needs_a_signed_in_patient_and_consent(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    start = local_start(days_until(TUESDAY), 12)
    anonymous = client_factory()
    r = await anonymous.post(patient_url(clinic.slug), json=visit(clinic, "root_canal", start))
    assert r.status_code == 401 and r.json()["error"]["code"] == "not_signed_in"

    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    no_consent = await patient.post(
        patient_url(clinic.slug), json=visit(clinic, "root_canal", start, consent=False)
    )
    assert no_consent.status_code == 422
    assert (await clinic.client.get("/api/v1/appointments")).json() == []


async def test_outside_hours_days_off_and_wrong_service_are_rejected(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)

    async def book(service: str, days: int, hour: int, minute: int, doctor: str) -> int:
        body = visit(clinic, service, local_start(days, hour, minute), doctor)
        return (await patient.post(patient_url(clinic.slug), json=body)).status_code

    assert await book("consultation", days_until(WEDNESDAY), 12, 45, "rao") == 409  # lunch gap
    assert await book("consultation", days_until(SATURDAY), 10, 0, "rao") == 409  # day off
    assert await book("cleaning", days_until(TUESDAY), 13, 0, "shah") == 422  # not his service


async def test_patient_lists_reschedules_and_cancels_their_own_visit(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    day = days_until(TUESDAY)
    booked = (
        await patient.post(
            patient_url(clinic.slug), json=visit(clinic, "root_canal", local_start(day, 12), "shah")
        )
    ).json()

    moved = await patient.post(
        patient_url(clinic.slug, f"appointments/{booked['id']}/reschedule"),
        json={"start_at": local_start(day, 15).isoformat()},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["start_at"] == local_start(day, 15).isoformat().replace("+00:00", "Z")

    cancelled = await patient.post(
        patient_url(clinic.slug, f"appointments/{booked['id']}/cancel"), json={}
    )
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["can_change"] is False
    freed = await patient.post(
        patient_url(clinic.slug), json=visit(clinic, "root_canal", local_start(day, 15), "shah")
    )
    assert freed.status_code == 201  # the slot came back


async def test_changes_inside_the_notice_window_are_refused(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    booked = (
        await patient.post(
            patient_url(clinic.slug),
            json=visit(clinic, "consultation", local_start(days_until(TUESDAY), 12), "shah"),
        )
    ).json()
    await execute(
        "UPDATE appointments SET start_at = now() + interval '2 hours', "
        "end_at = now() + interval '150 minutes'"
    )
    listed = (await patient.get(patient_url(clinic.slug))).json()
    assert listed[0]["can_change"] is False
    refused = await patient.post(
        patient_url(clinic.slug, f"appointments/{booked['id']}/cancel"), json={}
    )
    assert refused.status_code == 403 and refused.json()["error"]["code"] == "policy_window"


async def test_two_patients_racing_for_one_slot_get_one_booking(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    first, second = client_factory(), client_factory()
    await sign_in(first, clinic.slug, outbox, "first@example.com")
    await sign_in(second, clinic.slug, outbox, "second@example.com")
    body = visit(clinic, "root_canal", local_start(days_until(TUESDAY), 12), "shah")
    results = await asyncio.gather(
        first.post(patient_url(clinic.slug), json=body),
        second.post(patient_url(clinic.slug), json=body),
    )
    assert sorted(r.status_code for r in results) == [201, 409]
    assert len((await clinic.client.get("/api/v1/appointments")).json()) == 1


async def test_a_patients_own_visit_does_not_block_nearby_times_when_moving_it(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner_of_visit, other = client_factory(), client_factory()
    await sign_in(owner_of_visit, clinic.slug, outbox)
    await sign_in(other, clinic.slug, outbox, "other@example.com")
    day = days_until(TUESDAY)
    booked = (
        await owner_of_visit.post(
            patient_url(clinic.slug),
            json=visit(clinic, "root_canal", local_start(day, 12), "shah"),
        )
    ).json()

    def times(slots: list[dict[str, str]]) -> set[str]:
        return {s["start_at"] for s in slots}

    from tests.helpers import local_day

    base = {
        "service_id": clinic.services["root_canal"],
        "date": local_day(day),
        "staff_id": clinic.doctors["shah"],
    }
    url = f"/api/v1/public/{clinic.slug}/availability"
    nearby = local_start(day, 13).isoformat().replace("+00:00", "Z")
    plain = (await owner_of_visit.get(url, params=base)).json()
    assert nearby not in times(plain)  # their own visit blocks it for everyone else

    mine = (
        await owner_of_visit.get(url, params={**base, "exclude_appointment_id": booked["id"]})
    ).json()
    assert nearby in times(mine)  # ...but not for the patient who is moving it

    stranger = (
        await other.get(url, params={**base, "exclude_appointment_id": booked["id"]})
    ).json()
    assert nearby not in times(stranger)  # someone else's id changes nothing
