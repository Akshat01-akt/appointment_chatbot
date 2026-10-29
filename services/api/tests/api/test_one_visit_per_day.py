import pytest

from app.integrations.messaging.email import EmailMessage
from tests.api.test_dental_clinic_scenarios import MONDAY, TUESDAY, days_until
from tests.chat_helpers import call, install, last_tool_result, say, visitor_chat
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start
from tests.portal_helpers import PATIENT, patient_url, sign_in, visit


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


async def _signed_in(clinic: Clinic, factory: ClientFactory, outbox: list[EmailMessage]):  # type: ignore[no-untyped-def]
    patient = factory()
    await sign_in(patient, clinic.slug, outbox)
    return patient


async def test_a_second_visit_on_the_same_day_is_refused(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = await _signed_in(clinic, client_factory, outbox)
    day = days_until(TUESDAY)
    first = await patient.post(
        patient_url(clinic.slug), json=visit(clinic, "consultation", local_start(day, 12), "shah")
    )
    assert first.status_code == 201
    for service, doctor, hour in (("consultation", "shah", 17), ("consultation", "kapoor", 11)):
        again = await patient.post(
            patient_url(clinic.slug), json=visit(clinic, service, local_start(day, hour), doctor)
        )
        assert again.status_code == 409 and again.json()["error"]["code"] == "one_per_day", doctor
    assert len((await clinic.client.get("/api/v1/appointments")).json()) == 1


async def test_another_day_and_a_cancelled_visit_do_not_count(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = await _signed_in(clinic, client_factory, outbox)
    day = days_until(TUESDAY)
    first = (
        await patient.post(
            patient_url(clinic.slug),
            json=visit(clinic, "consultation", local_start(day, 12), "shah"),
        )
    ).json()
    next_week = await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "consultation", local_start(day + 7, 12), "shah"),
    )
    assert next_week.status_code == 201
    await patient.post(patient_url(clinic.slug, f"appointments/{first['id']}/cancel"), json={})
    rebooked = await patient.post(
        patient_url(clinic.slug), json=visit(clinic, "consultation", local_start(day, 14), "shah")
    )
    assert rebooked.status_code == 201


async def test_reschedule_onto_a_busy_day_is_refused_but_moving_within_a_day_works(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = await _signed_in(clinic, client_factory, outbox)
    tuesday, monday = days_until(TUESDAY), days_until(MONDAY)
    a = (
        await patient.post(
            patient_url(clinic.slug),
            json=visit(clinic, "consultation", local_start(tuesday, 12), "shah"),
        )
    ).json()
    await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "consultation", local_start(monday, 11), "kapoor"),
    )
    onto_monday = await patient.post(
        patient_url(clinic.slug, f"appointments/{a['id']}/reschedule"),
        json={
            "start_at": local_start(monday, 12).isoformat(),
            "staff_id": clinic.doctors["kapoor"],
        },
    )
    assert onto_monday.status_code == 409 and onto_monday.json()["error"]["code"] == "one_per_day"
    same_day = await patient.post(
        patient_url(clinic.slug, f"appointments/{a['id']}/reschedule"),
        json={"start_at": local_start(tuesday, 15).isoformat()},
    )
    assert same_day.status_code == 200


async def test_staff_may_still_book_two_visits_for_one_patient_on_a_day(clinic: Clinic) -> None:
    day = days_until(TUESDAY)
    for hour in (12, 15):
        r = await clinic.client.post(
            "/api/v1/appointments",
            json=clinic.booking(
                "consultation",
                local_start(day, hour),
                staff_id=clinic.doctors["shah"],
                customer={"name": "Priya", "email": PATIENT, "consent": True},
            ),
        )
        assert r.status_code == 201, r.text


async def test_maya_refuses_a_second_visit_on_the_same_day(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    patient = await _signed_in(clinic, client_factory, outbox)
    day = days_until(TUESDAY)
    await patient.post(
        patient_url(clinic.slug), json=visit(clinic, "consultation", local_start(day, 12), "shah")
    )
    seen: list[dict[str, object]] = []

    def capture(rec: object) -> object:
        seen.append(last_tool_result(rec))  # type: ignore[arg-type]
        return say("You already have a visit that day.")

    install(
        [
            call(
                "prepare_booking",
                {
                    "service_id": clinic.services["consultation"],
                    "start_at": local_start(day, 17).isoformat(),
                    "staff_id": clinic.doctors["shah"],
                    "customer_name": "Priya Nair",
                    "customer_email": PATIENT,
                    "consent_to_contact": True,
                },
            ),
            capture,
        ]
    )
    await visitor_chat(client_factory(), clinic.slug, "book me at 5pm too")
    assert seen[0]["error"] == "one_per_day"
