"""Patient scenarios against a dental clinic whose doctors keep different hours and weekly offs.

The clinic comes from tests/dental_clinic.py. Patients are checked two ways: through the booking
API (what the website calendar uses) and through the public chat with a scripted model, so the
real tools, availability engine and database run while the model's words are fixed.
"""

from datetime import datetime, timedelta
from typing import Any

import pytest
from httpx import AsyncClient

from tests.chat_helpers import call, install, last_tool_result, pending_id, say, visitor_chat
from tests.dental_clinic import DOCTORS, KOLKATA, Clinic, add_leave, build_dental_clinic
from tests.helpers import ClientFactory, local_day, local_start

MONDAY, TUESDAY, WEDNESDAY, THURSDAY, FRIDAY, SATURDAY, SUNDAY = range(7)
NAMES = {key: spec[0] for key, spec in DOCTORS.items()}


def days_until(weekday: int) -> int:
    """Days from today to the next given weekday, at least 3 days out (clears any lead time)."""
    today = datetime.now(KOLKATA).date()
    ahead = 3
    while (today + timedelta(days=ahead)).weekday() != weekday:
        ahead += 1
    return ahead


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


async def slots(
    clinic: Clinic, service: str, days_ahead: int, doctor: str | None = None
) -> list[tuple[str, str]]:
    """What the calendar shows a patient: (doctor key, local start 'HH:MM'), earliest first."""
    params = {"service_id": clinic.services[service], "date": local_day(days_ahead)}
    if doctor:
        params["staff_id"] = clinic.doctors[doctor]
    response = await clinic.client.get("/api/v1/availability", params=params)
    assert response.status_code == 200, response.text
    by_id = {staff_id: key for key, staff_id in clinic.doctors.items()}
    found = [
        (by_id[s["staff_id"]], datetime.fromisoformat(s["start_at"]).astimezone(KOLKATA))
        for s in response.json()
    ]
    return [(key, f"{when:%H:%M}") for key, when in sorted(found, key=lambda x: (x[1], x[0]))]


def doctors_in(found: list[tuple[str, str]]) -> set[str]:
    return {doctor for doctor, _ in found}


async def book_through_chat(
    clinic: Clinic,
    visitor: AsyncClient,
    service: str,
    start: datetime,
    name: str,
    doctor: str | None = None,
) -> dict[str, Any]:
    """A patient asks to book, hears the summary, says yes. Returns the confirm tool's result."""
    arguments: dict[str, Any] = {
        "service_id": clinic.services[service],
        "start_at": start.isoformat(),
        "customer_name": name,
        "customer_email": f"{name.split()[0].lower()}@example.com",
        "consent_to_contact": True,
    }
    if doctor:
        arguments["staff_id"] = clinic.doctors[doctor]
    install([call("prepare_booking", arguments), lambda rec: say(last_tool_result(rec)["summary"])])
    token = (await visitor_chat(visitor, clinic.slug, f"Book me, I'm {name}"))["conversation_token"]
    confirmation = await pending_id()
    assert confirmation, "the assistant should have prepared a booking to confirm"
    install(
        [
            call("confirm_pending_action", {"confirmation_id": confirmation}),
            lambda rec: say(str(last_tool_result(rec))),
        ]
    )
    await visitor_chat(visitor, clinic.slug, "yes, confirm", token)
    appointments = (await clinic.client.get("/api/v1/appointments")).json()
    return {"appointments": appointments}


# ------------------------------------------------------------------ weekly hours and week offs


async def test_every_doctor_is_offered_only_on_working_days_and_inside_their_hours(
    clinic: Clinic,
) -> None:
    for offset in range(3, 10):  # seven consecutive days: every weekday once
        weekday = (datetime.now(KOLKATA).date() + timedelta(days=offset)).weekday()
        for key, (_, _, _, hours) in DOCTORS.items():
            found = await slots(clinic, "consultation", offset, doctor=key)
            if weekday not in hours:
                assert found == [], f"{key} should be off on weekday {weekday}"
                continue
            spans = hours[weekday]
            starts = [t for _, t in found]
            assert starts, f"{key} should be bookable on weekday {weekday}"
            assert starts[0] == spans[0][0], key
            last_end = (datetime.strptime(spans[-1][1], "%H:%M") - timedelta(minutes=30)).strftime(
                "%H:%M"
            )
            assert starts[-1] == last_end, key  # a 30-minute visit must finish by closing time


async def test_a_split_shift_leaves_no_slots_over_the_lunch_break(clinic: Clinic) -> None:
    found = [t for _, t in await slots(clinic, "consultation", days_until(WEDNESDAY), "rao")]
    assert "12:30" in found  # ends exactly at 13:00
    assert not [t for t in found if "12:30" < t < "14:00"]  # nothing crosses or sits in lunch
    assert "14:00" in found and found[-1] == "16:30"


async def test_a_long_treatment_must_fit_before_the_doctor_finishes(clinic: Clinic) -> None:
    found = [t for _, t in await slots(clinic, "root_canal", days_until(TUESDAY))]
    assert found[0] == "12:00"
    assert found[-1] == "18:30"  # 90 minutes, so the 20:00 finish means 18:30 is the last start


async def test_a_treatment_is_offered_only_by_doctors_who_perform_it(clinic: Clinic) -> None:
    tuesday, monday = days_until(TUESDAY), days_until(MONDAY)
    assert doctors_in(await slots(clinic, "root_canal", tuesday)) == {"shah"}
    assert await slots(clinic, "root_canal", monday) == []  # Dr Shah is off on Mondays
    assert doctors_in(await slots(clinic, "whitening", monday)) == {"kapoor"}
    assert doctors_in(await slots(clinic, "braces", monday)) == {"mehta"}


async def test_sunday_is_closed_for_everyone(clinic: Clinic) -> None:
    sunday = days_until(SUNDAY)
    for service in ("consultation", "cleaning", "root_canal", "whitening", "braces"):
        assert await slots(clinic, service, sunday) == [], service


async def test_with_no_preferred_doctor_the_patient_sees_whoever_is_working(clinic: Clinic) -> None:
    assert doctors_in(await slots(clinic, "consultation", days_until(SATURDAY))) == {
        "shah",
        "kapoor",
        "mehta",
    }  # Dr Rao has Saturdays off
    assert doctors_in(await slots(clinic, "consultation", days_until(MONDAY))) == {
        "rao",
        "kapoor",
        "mehta",
    }  # Dr Shah has Mondays off


async def test_a_doctors_leave_removes_only_that_doctor_on_that_day(clinic: Clinic) -> None:
    monday = days_until(MONDAY)
    assert "kapoor" in doctors_in(await slots(clinic, "consultation", monday))
    await add_leave(clinic, "kapoor", local_day(monday))
    after = await slots(clinic, "consultation", monday)
    assert "kapoor" not in doctors_in(after) and "rao" in doctors_in(after)
    assert doctors_in(await slots(clinic, "consultation", monday + 7)) >= {"kapoor"}  # next week


# ------------------------------------------------------------------ booking through the website


async def test_without_a_preferred_doctor_each_booking_goes_to_a_different_free_doctor(
    clinic: Clinic,
) -> None:
    saturday = days_until(SATURDAY)
    start = local_start(saturday, 12)  # all three Saturday doctors are on at noon
    assigned: list[str] = []
    for patient in ("Asha", "Bela", "Chitra"):
        r = await clinic.client.post(
            "/api/v1/appointments",
            json=clinic.booking(
                "consultation",
                start,
                customer={"name": patient, "email": f"{patient}@example.com", "consent": True},
            ),
        )
        assert r.status_code == 201, r.text
        assigned.append(r.json()["staff_id"])
    by_id = {v: k for k, v in clinic.doctors.items()}
    assert {by_id[s] for s in assigned} == {"shah", "kapoor", "mehta"}
    full = await clinic.client.post(
        "/api/v1/appointments", json=clinic.booking("consultation", start)
    )
    assert full.status_code == 409 and full.json()["error"]["code"] == "slot_unavailable"


async def test_a_patient_cannot_book_outside_a_doctors_hours_or_on_their_day_off(
    clinic: Clinic,
) -> None:
    def attempt(service: str, days: int, hour: int, minute: int, doctor: str) -> Any:
        return clinic.client.post(
            "/api/v1/appointments",
            json=clinic.booking(
                service, local_start(days, hour, minute), staff_id=clinic.doctors[doctor]
            ),
        )

    wednesday, tuesday, saturday = days_until(WEDNESDAY), days_until(TUESDAY), days_until(SATURDAY)
    assert (await attempt("consultation", wednesday, 12, 45, "rao")).status_code == 409  # lunch
    assert (await attempt("consultation", saturday, 10, 0, "rao")).status_code == 409  # day off
    assert (await attempt("root_canal", tuesday, 11, 0, "shah")).status_code == 409  # not started
    assert (
        await attempt("root_canal", tuesday, 19, 0, "shah")
    ).status_code == 409  # runs past 20:00
    not_theirs = await attempt("cleaning", tuesday, 13, 0, "shah")  # Dr Shah does not clean teeth
    assert (
        not_theirs.status_code == 422 and not_theirs.json()["error"]["code"] == "staff_not_eligible"
    )
    assert (await attempt("root_canal", tuesday, 12, 0, "shah")).status_code == 201


async def test_cancelling_gives_the_slot_back_to_the_next_patient(clinic: Clinic) -> None:
    tuesday = days_until(TUESDAY)
    booked = await clinic.client.post(
        "/api/v1/appointments",
        json=clinic.booking(
            "root_canal", local_start(tuesday, 12), staff_id=clinic.doctors["shah"]
        ),
    )
    assert booked.status_code == 201
    taken = await slots(clinic, "root_canal", tuesday)
    assert "12:00" not in [t for _, t in taken] and "13:15" not in [t for _, t in taken]
    assert "13:30" in [t for _, t in taken]  # the 90-minute treatment blocks until 13:30

    cancelled = await clinic.client.post(
        f"/api/v1/appointments/{booked.json()['id']}/cancel", json={}
    )
    assert cancelled.status_code == 200
    assert "12:00" in [t for _, t in await slots(clinic, "root_canal", tuesday)]


# ------------------------------------------------------------------ the chatbot as the patient's front door


async def test_patient_checks_availability_and_books_a_root_canal_through_the_chat(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    visitor = client_factory()
    tuesday = days_until(TUESDAY)

    # Turn 1: "Do you do root canals, and when is someone free on Tuesday?"
    install(
        [
            call(
                "check_availability",
                {"service_id": clinic.services["root_canal"], "date": local_day(tuesday)},
            ),
            lambda rec: say("Dr Shah has times on Tuesday."),
        ]
    )
    await visitor_chat(visitor, clinic.slug, "Can I get a root canal on Tuesday?")
    # the tool result is what the model saw; here we re-run the same call via a second script
    offered: list[dict[str, Any]] = []

    def remember(rec: Any) -> Any:
        offered.extend(last_tool_result(rec)["available"])
        return say("ok")

    install(
        [
            call(
                "check_availability",
                {"service_id": clinic.services["root_canal"], "date": local_day(tuesday)},
            ),
            remember,
        ]
    )
    await visitor_chat(visitor, clinic.slug, "What times?")
    assert offered and all(o["staff"] == ["Dr Vikram Shah"] for o in offered)
    assert offered[0]["local_time"].startswith("12:00")  # earliest offered time is his start

    start = datetime.fromisoformat(offered[0]["start_at"])
    result = await book_through_chat(clinic, visitor, "root_canal", start, "Rohan Gupta")
    booked = result["appointments"]
    assert len(booked) == 1
    assert booked[0]["staff_name"] == "Dr Vikram Shah" and booked[0]["status"] == "confirmed"
    assert datetime.fromisoformat(booked[0]["start_at"]) == start
    assert "12:00" not in [t for _, t in await slots(clinic, "root_canal", tuesday)]


async def test_a_second_patient_in_the_chat_cannot_take_a_slot_that_was_just_booked(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    tuesday = days_until(TUESDAY)
    start = local_start(tuesday, 14)
    await book_through_chat(clinic, client_factory(), "root_canal", start, "First Patient")

    latecomer = client_factory()
    results: list[dict[str, Any]] = []

    def capture(rec: Any) -> Any:
        results.append(last_tool_result(rec))
        return say("Sorry, that time was just taken.")

    install(
        [
            call(
                "prepare_booking",
                {
                    "service_id": clinic.services["root_canal"],
                    "start_at": start.isoformat(),
                    "customer_name": "Second Patient",
                    "customer_phone": "+91 98765 43210",
                    "consent_to_contact": True,
                },
            ),
            capture,
        ]
    )
    await visitor_chat(latecomer, clinic.slug, "Book me the same time please")
    assert results[0]["error"] == "slot_unavailable"
    assert len((await clinic.client.get("/api/v1/appointments")).json()) == 1


async def test_a_patient_asking_about_the_clinic_is_given_the_clinics_own_answers(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    llm = install(
        [say("Yes, we accept most insurers."), say("Free basement parking."), say("Yes.")]
    )
    visitor = client_factory()
    first = await visitor_chat(visitor, clinic.slug, "Do you accept dental insurance?")
    token = first["conversation_token"]
    assert "cashless claims" in llm.calls[0].system

    await visitor_chat(visitor, clinic.slug, "Is there parking for patients?", token)
    assert "basement" in llm.calls[1].system

    await visitor_chat(visitor, clinic.slug, "What is your cancellation policy?", token)
    assert "24 hours" in llm.calls[2].system


async def test_every_turn_gives_the_model_the_real_ids_and_any_pending_confirmation(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    """Between turns the model only sees message text, so a live model used to invent ids such as
    service_id="root-canal-treatment" and a fake confirmation_id. The prompt must carry the real
    ones on every turn."""
    visitor = client_factory()
    llm = install(
        [
            say("Hello!"),
            call(
                "prepare_booking",
                {
                    "service_id": clinic.services["root_canal"],
                    "start_at": local_start(days_until(TUESDAY), 12).isoformat(),
                    "customer_name": "Rohan Gupta",
                    "customer_email": "rohan@example.com",
                    "consent_to_contact": True,
                },
            ),
            say("Shall I confirm?"),
            say("Confirming."),
        ]
    )
    token = (await visitor_chat(visitor, clinic.slug, "Hi"))["conversation_token"]
    first = llm.calls[0].system
    assert clinic.services["root_canal"] in first and "Root Canal Treatment" in first
    assert clinic.doctors["shah"] in first and "Dr Vikram Shah" in first
    assert "Pending" not in first

    await visitor_chat(visitor, clinic.slug, "Book a root canal Tuesday noon, I'm Rohan", token)
    await visitor_chat(visitor, clinic.slug, "yes", token)
    confirmation = await pending_id()
    assert confirmation and confirmation in llm.calls[3].system
