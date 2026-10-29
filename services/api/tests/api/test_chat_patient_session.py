from typing import Any

import pytest

from app.integrations.messaging.email import EmailMessage
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.chat_helpers import call, install, last_tool_result, pending_id, say, visitor_chat
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start
from tests.portal_helpers import PATIENT, patient_url, sign_in, visit


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


async def _booked_on_the_page(
    clinic: Clinic, visitor: Any, outbox: list[EmailMessage]
) -> dict[str, Any]:
    await sign_in(visitor, clinic.slug, outbox)
    r = await visitor.post(
        patient_url(clinic.slug),
        json=visit(clinic, "root_canal", local_start(days_until(TUESDAY), 12), "shah"),
    )
    assert r.status_code == 201
    booked: dict[str, Any] = r.json()
    return booked


async def test_a_signed_in_patient_can_cancel_a_visit_booked_on_the_page_through_maya(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    visitor = client_factory()
    booked = await _booked_on_the_page(clinic, visitor, outbox)

    install(
        [
            call("prepare_cancellation", {"appointment_id": booked["id"]}),
            lambda rec: say(f"Please confirm: {last_tool_result(rec)['summary']}"),
        ]
    )
    token = (await visitor_chat(visitor, clinic.slug, "cancel my root canal"))["conversation_token"]
    install([call("confirm_pending_action", {"confirmation_id": await pending_id()}), say("Done.")])
    await visitor_chat(visitor, clinic.slug, "yes", token)

    visits = (await clinic.client.get("/api/v1/appointments")).json()
    assert [a["status"] for a in visits] == ["cancelled"]


async def test_maya_lists_the_patients_visits_made_outside_the_chat(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    visitor = client_factory()
    booked = await _booked_on_the_page(clinic, visitor, outbox)
    seen: list[dict[str, Any]] = []

    def capture(rec: Any) -> Any:
        seen.append(last_tool_result(rec))
        return say("You have one visit.")

    install([call("get_customer_appointments", {}), capture])
    await visitor_chat(visitor, clinic.slug, "what visits do I have?")
    assert [a["appointment_id"] for a in seen[0]["appointments"]] == [booked["id"]]


async def test_an_anonymous_chat_still_sees_only_its_own_conversation(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    booked = await _booked_on_the_page(clinic, client_factory(), outbox)
    seen: list[dict[str, Any]] = []

    def capture(rec: Any) -> Any:
        seen.append(last_tool_result(rec))
        return say("Please sign in to change that visit.")

    install([call("prepare_cancellation", {"appointment_id": booked["id"]}), capture])
    await visitor_chat(client_factory(), clinic.slug, "cancel my root canal")  # no sign-in cookie
    assert seen[0]["error"] == "unknown_appointment"
    assert (await clinic.client.get("/api/v1/appointments")).json()[0]["status"] == "confirmed"


async def test_a_booking_in_chat_uses_the_verified_email_not_one_the_model_passes(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    visitor = client_factory()
    await sign_in(visitor, clinic.slug, outbox)
    start = local_start(days_until(TUESDAY), 14)
    install(
        [
            call(
                "prepare_booking",
                {
                    "service_id": clinic.services["consultation"],
                    "start_at": start.isoformat(),
                    "staff_id": clinic.doctors["shah"],
                    "customer_name": "Priya Nair",
                    "customer_email": "someone-else@example.com",
                    "consent_to_contact": True,
                },
            ),
            say("Confirm?"),
        ]
    )
    token = (await visitor_chat(visitor, clinic.slug, "book me"))["conversation_token"]
    install([call("confirm_pending_action", {"confirmation_id": await pending_id()}), say("Done.")])
    await visitor_chat(visitor, clinic.slug, "yes", token)
    visits = (await clinic.client.get("/api/v1/appointments")).json()
    assert [a["customer_email"] for a in visits] == [PATIENT]


async def test_the_prompt_names_the_signed_in_patient(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    visitor = client_factory()
    await sign_in(visitor, clinic.slug, outbox)
    llm = install([say("Hi!"), say("Hello again")])
    await visitor_chat(visitor, clinic.slug, "hi")
    assert f"Signed-in patient: {PATIENT}" in llm.calls[0].system
    await visitor_chat(client_factory(), clinic.slug, "hi")
    assert "Signed-in patient" not in llm.calls[1].system
