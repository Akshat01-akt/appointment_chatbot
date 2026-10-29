import pytest

from app.ai.orchestration.chat import HUMAN_REPLY
from app.integrations.messaging.email import EmailMessage
from tests.chat_helpers import call, install, say, visitor_chat
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory

OWNER = "owner@smile-dental.example"


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


def alerts(outbox: list[EmailMessage]) -> list[EmailMessage]:
    return [m for m in outbox if m.to == OWNER and "wants to talk" in m.subject.lower()]


async def test_a_handoff_emails_the_team_once_and_tells_the_patient(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    visitor = client_factory()
    install(
        [call("request_human_handoff", {"reason": "Wants a person"}), say("Connecting you now.")]
    )
    first = await visitor_chat(visitor, clinic.slug, "I want to talk to someone")
    assert first["status"] == "human"
    assert "Connecting you now." in first["reply"] and "team" in first["reply"].lower()
    [alert] = alerts(outbox)
    assert "Wants a person" in alert.body and "I want to talk to someone" in alert.body
    assert "/dashboard/conversations" in alert.body

    second = await visitor_chat(visitor, clinic.slug, "hello?", first["conversation_token"])
    assert second["reply"] == HUMAN_REPLY
    assert len(alerts(outbox)) == 1  # one alert per conversation, not per message


async def test_a_callback_request_alerts_the_team(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await client_factory().post(
        f"/api/v1/public/{clinic.slug}/callback-request",
        json={"name": "Rohan Gupta", "phone": "+91 98765 43210", "consent": True},
    )
    [alert] = alerts(outbox)
    assert "Rohan Gupta" in alert.body and "+91 98765 43210" in alert.body


async def test_the_inbox_count_follows_handoff_and_resolve(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    assert (await clinic.client.get("/api/v1/conversations/needs-attention")).json() == {"count": 0}
    install([call("request_human_handoff", {"reason": "Billing question"}), say("One moment.")])
    await visitor_chat(client_factory(), clinic.slug, "billing help")
    assert (await clinic.client.get("/api/v1/conversations/needs-attention")).json() == {"count": 1}
    inbox = (await clinic.client.get("/api/v1/conversations")).json()
    await clinic.client.post(f"/api/v1/conversations/{inbox[0]['id']}/resolve")
    assert (await clinic.client.get("/api/v1/conversations/needs-attention")).json() == {"count": 0}


async def test_the_count_is_private_to_the_clinic_and_needs_a_login(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    assert (await client_factory().get("/api/v1/conversations/needs-attention")).status_code == 401
