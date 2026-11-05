import json

import httpx
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import Settings
from app.integrations.messaging.email import EmailMessage
from app.integrations.messaging.push import FcmSender, InMemoryPushSender, PushError, PushMessage
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start
from tests.portal_helpers import patient_url, sign_in, visit

DEVICES = "/api/v1/notifications/devices"
OWNER_PHONE = "owner-phone-token-0123456789"
PATIENT_PHONE = "patient-phone-token-0123456789"


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


def device(token: str, platform: str = "android") -> dict[str, str]:
    return {"token": token, "platform": platform}


async def book_as_patient(clinic: Clinic, patient: httpx.AsyncClient) -> dict[str, str]:
    start = local_start(days_until(TUESDAY), 12)
    r = await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "root_canal", start, "shah", phone="+91 99999 00000"),
    )
    assert r.status_code == 201, r.text
    body: dict[str, str] = r.json()
    return body


async def test_a_staff_member_registers_and_removes_a_device(clinic: Clinic) -> None:
    r = await clinic.client.put(DEVICES, json=device(OWNER_PHONE))
    assert r.status_code == 200 and r.json() == {"registered": True}
    assert (
        await clinic.client.put(DEVICES, json=device(OWNER_PHONE))
    ).status_code == 200  # again is fine
    gone = await clinic.client.post(f"{DEVICES}/remove", json=device(OWNER_PHONE))
    assert gone.status_code == 204


async def test_registering_a_device_needs_a_login_and_a_real_token(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    anonymous = client_factory()
    assert (await anonymous.put(DEVICES, json=device(OWNER_PHONE))).status_code == 401
    assert (await clinic.client.put(DEVICES, json=device("short"))).status_code == 422
    assert (
        await clinic.client.put(DEVICES, json=device(OWNER_PHONE, "toaster"))
    ).status_code == 422


async def test_a_patient_booking_pushes_to_the_clinic_team_and_the_patient(
    clinic: Clinic,
    client_factory: ClientFactory,
    outbox: list[EmailMessage],
    push_outbox: list[PushMessage],
) -> None:
    await clinic.client.put(DEVICES, json=device(OWNER_PHONE))
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    assert (
        await patient.put(patient_url(clinic.slug, "device"), json=device(PATIENT_PHONE))
    ).status_code == 200

    await book_as_patient(clinic, patient)

    to_owner = [m for m in push_outbox if m.token == OWNER_PHONE]
    to_patient = [m for m in push_outbox if m.token == PATIENT_PHONE]
    assert len(to_owner) == 1 and to_owner[0].kind.startswith("appointment")
    assert "Priya" not in to_owner[0].title + to_owner[0].body  # no patient name on a lock screen
    assert len(to_patient) == 1
    assert to_patient[0].title == "Your appointment is confirmed"
    assert to_patient[0].link == f"/book/{clinic.slug}/appointments"
    # No treatment or doctor in text that crosses the phone's notification shade.
    assert "Root Canal" not in to_patient[0].body and "Shah" not in to_patient[0].body


async def test_a_patient_only_hears_about_their_own_visits(
    clinic: Clinic,
    client_factory: ClientFactory,
    outbox: list[EmailMessage],
    push_outbox: list[PushMessage],
) -> None:
    other = client_factory()
    await sign_in(other, clinic.slug, outbox, email="someone.else@example.com")
    await other.put(patient_url(clinic.slug, "device"), json=device(PATIENT_PHONE))
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    await book_as_patient(clinic, patient)
    assert [m for m in push_outbox if m.token == PATIENT_PHONE] == []


async def test_a_patient_device_needs_a_patient_sign_in(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    r = await client_factory().put(patient_url(clinic.slug, "device"), json=device(PATIENT_PHONE))
    assert r.status_code == 401


async def test_a_removed_device_gets_nothing(
    clinic: Clinic,
    client_factory: ClientFactory,
    outbox: list[EmailMessage],
    push_outbox: list[PushMessage],
) -> None:
    await clinic.client.put(DEVICES, json=device(OWNER_PHONE))
    await clinic.client.post(f"{DEVICES}/remove", json=device(OWNER_PHONE))
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    await book_as_patient(clinic, patient)
    assert [m for m in push_outbox if m.token == OWNER_PHONE] == []


async def test_nobody_can_remove_someone_elses_device(
    clinic: Clinic,
    client_factory: ClientFactory,
    push_outbox: list[PushMessage],
    outbox: list[EmailMessage],
) -> None:
    await clinic.client.put(DEVICES, json=device(OWNER_PHONE))
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    await patient.post(patient_url(clinic.slug, "device/remove"), json=device(OWNER_PHONE))
    await book_as_patient(clinic, patient)
    assert [m for m in push_outbox if m.token == OWNER_PHONE]  # still registered


async def test_a_dead_token_is_forgotten(
    clinic: Clinic,
    client_factory: ClientFactory,
    push_sender: InMemoryPushSender,
    outbox: list[EmailMessage],
) -> None:
    await clinic.client.put(DEVICES, json=device(OWNER_PHONE))
    push_sender.dead_tokens.add(OWNER_PHONE)
    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    await book_as_patient(clinic, patient)
    push_sender.dead_tokens.clear()  # the device would work now, but the server already dropped it
    start = local_start(days_until(TUESDAY) + 7, 12)
    again = await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "root_canal", start, "shah", phone="+91 99999 00000"),
    )
    assert again.status_code == 201, again.text
    assert [m for m in push_sender.outbox if m.token == OWNER_PHONE] == []


async def test_a_handoff_request_pushes_to_the_team(
    clinic: Clinic, client_factory: ClientFactory, push_outbox: list[PushMessage]
) -> None:
    await clinic.client.put(DEVICES, json=device(OWNER_PHONE))
    r = await client_factory().post(
        f"/api/v1/public/{clinic.slug}/callback-request",
        json={"name": "Rohan Gupta", "phone": "+91 98765 43210", "consent": True},
    )
    assert r.status_code < 300, r.text
    [m] = [m for m in push_outbox if m.token == OWNER_PHONE]
    assert m.kind == "callback.requested"


# --- the FCM sender, against a fake Google -----------------------------------------------------


def _credentials(tmp_path: object) -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode()
    path = tmp_path / "firebase.json"  # type: ignore[operator]
    path.write_text(json.dumps({"client_email": "svc@example.iam", "private_key": pem}))
    return str(path)


def _sender(tmp_path: object, handler: httpx.MockTransport) -> FcmSender:
    settings = Settings(
        push_backend="fcm",
        firebase_project_id="demo-project",
        firebase_credentials_file=_credentials(tmp_path),
    )
    return FcmSender(settings, httpx.AsyncClient(transport=handler))


async def test_fcm_sender_signs_in_once_and_posts_the_message(tmp_path: object) -> None:
    seen: list[httpx.Request] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600})
        return httpx.Response(200, json={"name": "projects/demo-project/messages/1"})

    sender = _sender(tmp_path, httpx.MockTransport(handle))
    assert await sender.send(PushMessage("device-1" * 4, "Hi", "There", "/x", "k")) is True
    assert await sender.send(PushMessage("device-2" * 4, "Hi", "There")) is True
    sends = [r for r in seen if r.url.host == "fcm.googleapis.com"]
    assert len(sends) == 2 and len([r for r in seen if r.url.host == "oauth2.googleapis.com"]) == 1
    assert sends[0].url.path == "/v1/projects/demo-project/messages:send"
    assert sends[0].headers["authorization"] == "Bearer tok"
    sent = json.loads(sends[0].content)["message"]
    assert sent["notification"] == {"title": "Hi", "body": "There"} and sent["data"]["link"] == "/x"


async def test_fcm_sender_reports_a_dead_token_and_raises_on_other_errors(tmp_path: object) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.host == "oauth2.googleapis.com":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 3600})
        token = json.loads(request.content)["message"]["token"]
        if token.startswith("dead"):
            return httpx.Response(404, json={"error": {"status": "NOT_FOUND"}})
        if token.startswith("bad"):
            return httpx.Response(
                400,
                json={
                    "error": {"status": "INVALID_ARGUMENT", "message": "Invalid data payload key"}
                },
            )
        return httpx.Response(500, json={})

    sender = _sender(tmp_path, httpx.MockTransport(handle))
    assert await sender.send(PushMessage("dead" * 8, "t", "b")) is False
    # A 400 about our own message does not delete anybody's device.
    with pytest.raises(PushError):
        await sender.send(PushMessage("bad" * 8, "t", "b"))
    with pytest.raises(PushError):
        await sender.send(PushMessage("live" * 8, "t", "b"))


def test_fcm_needs_its_settings() -> None:
    with pytest.raises(ValueError, match="firebase_project_id"):
        Settings(push_backend="fcm")


async def test_a_mail_failure_does_not_stop_the_push(
    clinic: Clinic,
    client_factory: ClientFactory,
    push_outbox: list[PushMessage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.integrations.messaging.email import InMemoryEmailSender

    async def broken(self: InMemoryEmailSender, message: EmailMessage) -> None:
        raise RuntimeError("SMTP is down")

    monkeypatch.setattr(InMemoryEmailSender, "send", broken)
    await clinic.client.put(DEVICES, json=device(OWNER_PHONE))
    r = await client_factory().post(
        f"/api/v1/public/{clinic.slug}/callback-request",
        json={"name": "Rohan Gupta", "phone": "+91 98765 43210", "consent": True},
    )
    assert r.status_code < 300, r.text
    assert [m.kind for m in push_outbox if m.token == OWNER_PHONE] == ["callback.requested"]
