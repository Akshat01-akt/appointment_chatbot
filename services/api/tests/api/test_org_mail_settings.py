import smtplib
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import secrets
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_engine
from app.integrations.messaging import org_mail
from app.integrations.messaging.email import EmailMessage, InMemoryEmailSender
from app.models.organization import OrganizationMailSettings
from tests.helpers import ClientFactory, Outbox
from tests.security.test_rbac_and_invitations import _join, _owner

URL = "/api/v1/organizations/me/mail"
GMAIL = {"provider": "gmail", "username": "clinic@gmail.com", "password": "abcd efgh ijkl mnop"}


async def org_id(client: AsyncClient) -> str:
    me = (await client.get("/api/v1/auth/me")).json()
    return str(me["memberships"][0]["organization_id"])


async def stored(org: str) -> OrganizationMailSettings | None:
    async with AsyncSession(get_engine()) as db:
        return (
            await db.execute(
                select(OrganizationMailSettings).where(
                    OrganizationMailSettings.organization_id == org
                )
            )
        ).scalar_one_or_none()


@pytest.fixture
def clinic_box(monkeypatch: pytest.MonkeyPatch) -> InMemoryEmailSender:
    """Stands in for the clinic's own SMTP account."""
    box = InMemoryEmailSender()
    monkeypatch.setattr(org_mail, "build_sender", lambda row: box)
    return box


async def test_nothing_is_set_up_at_first(client_factory: ClientFactory, outbox: Outbox) -> None:
    owner = await _owner(client_factory, outbox)
    r = await owner.get(URL)
    assert r.status_code == 200 and r.json() is None


async def test_gmail_preset_fixes_the_server_and_never_returns_the_password(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    r = await owner.put(URL, json={**GMAIL, "smtp_host": "evil.example", "smtp_port": 25})
    assert r.status_code == 200, r.text
    body = r.json()
    assert (body["smtp_host"], body["smtp_port"], body["smtp_security"]) == (
        "smtp.gmail.com",
        587,
        "starttls",
    )
    assert body["from_email"] == "clinic@gmail.com" and body["has_password"] is True
    assert "password" not in body and "abcd" not in r.text
    assert "abcd" not in (await owner.get(URL)).text


async def test_the_password_is_encrypted_at_rest(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(URL, json=GMAIL)
    row = await stored(await org_id(owner))
    assert row is not None
    assert "abcd" not in row.password_encrypted
    assert secrets.decrypt(row.password_encrypted) == GMAIL["password"]


async def test_an_update_without_a_password_keeps_the_saved_one(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    first = await stored_after(owner, GMAIL)
    await owner.put(
        URL, json={"provider": "gmail", "username": "other@gmail.com", "from_name": "Smile"}
    )
    row = await stored(await org_id(owner))
    assert row is not None and row.password_encrypted == first
    assert row.username == "other@gmail.com" and row.from_name == "Smile"


async def stored_after(owner: AsyncClient, payload: dict[str, Any]) -> str:
    assert (await owner.put(URL, json=payload)).status_code == 200
    row = await stored(await org_id(owner))
    assert row is not None
    return row.password_encrypted


async def test_a_first_save_needs_a_password_and_bad_input_is_refused(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    assert (
        await owner.put(URL, json={"provider": "gmail", "username": "a@gmail.com"})
    ).status_code == 422
    assert (await owner.put(URL, json={**GMAIL, "username": "not-an-email"})).status_code == 422
    custom = {
        "provider": "custom",
        "username": "u",
        "password": "p",
        "from_email": "me@clinic.example",
    }
    assert (await owner.put(URL, json=custom)).status_code == 422  # no server given
    bad_port = {
        **custom,
        "smtp_host": "mail.clinic.example",
        "smtp_port": 5432,
        "smtp_security": "ssl",
    }
    assert (await owner.put(URL, json=bad_port)).status_code == 422  # not a mail port
    bad_host = {**bad_port, "smtp_port": 587, "smtp_host": "http://x/"}
    assert (await owner.put(URL, json=bad_host)).status_code == 422
    assert await stored(await org_id(owner)) is None


async def test_a_custom_server_is_saved(client_factory: ClientFactory, outbox: Outbox) -> None:
    owner = await _owner(client_factory, outbox)
    body = {
        "provider": "custom",
        "username": "mailer",
        "password": "s3cret",
        "from_email": "Hello@Clinic.Example",
        "from_name": "Bright Smile",
        "smtp_host": "Mail.Clinic.Example",
        "smtp_port": 465,
        "smtp_security": "ssl",
    }
    r = await owner.put(URL, json=body)
    assert r.status_code == 200, r.text
    assert r.json()["smtp_host"] == "mail.clinic.example"
    assert r.json()["from_email"] == "hello@clinic.example"


@pytest.mark.parametrize("host", ["127.0.0.1", "localhost", "10.0.0.5", "169.254.169.254", "db"])
async def test_servers_inside_our_network_are_refused_outside_development(
    host: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    live = get_settings().model_copy(update={"environment": "production"})
    monkeypatch.setattr(org_mail, "get_settings", lambda: live)
    with pytest.raises(AppError) as refused:
        await org_mail.check_target(host, 587)
    assert refused.value.status_code == 422


async def test_only_owners_and_admins_can_see_or_change_it(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(URL, json=GMAIL)
    staff = await _join(client_factory, outbox, owner, "staff@example.com", "receptionist")
    assert (await staff.get(URL)).status_code == 403
    assert (await staff.put(URL, json=GMAIL)).status_code == 403
    assert (await staff.delete(URL)).status_code == 403
    assert (await staff.post(f"{URL}/test")).status_code == 403
    assert (await client_factory().get(URL)).status_code == 401


async def test_another_clinic_never_sees_it(client_factory: ClientFactory, outbox: Outbox) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(URL, json=GMAIL)
    other = await _owner(client_factory, outbox, "other@example.com", "Other Clinic")
    assert (await other.get(URL)).json() is None


async def test_mail_goes_from_the_clinics_account_when_set(
    client_factory: ClientFactory, outbox: Outbox, clinic_box: InMemoryEmailSender
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(URL, json=GMAIL)
    org = await org_id(owner)
    platform = InMemoryEmailSender()
    router = org_mail.RoutingEmailSender(platform)

    await router.send(EmailMessage(to="p@example.com", subject="Hi", body="x", organization_id=org))  # type: ignore[arg-type]
    assert [m.to for m in clinic_box.outbox] == ["p@example.com"] and platform.outbox == []
    row = await stored(org)
    assert row is not None and row.last_status == "ok" and row.last_error is None


async def test_a_failing_clinic_account_falls_back_to_the_platform_and_says_why(
    client_factory: ClientFactory,
    outbox: Outbox,
    clinic_box: InMemoryEmailSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(URL, json=GMAIL)
    org = await org_id(owner)

    async def refuse(message: EmailMessage) -> None:
        raise smtplib.SMTPAuthenticationError(535, b"5.7.8 abcd efgh ijkl mnop rejected")

    monkeypatch.setattr(clinic_box, "send", refuse)
    platform = InMemoryEmailSender()
    await org_mail.RoutingEmailSender(platform).send(
        EmailMessage(to="p@example.com", subject="Hi", body="x", organization_id=org)  # type: ignore[arg-type]
    )
    assert [m.to for m in platform.outbox] == ["p@example.com"]  # still delivered
    assert platform.outbox[0].organization_id is None
    shown = (await owner.get(URL)).json()
    assert shown["status"] == "failed" and "app password" in shown["last_error"]
    assert "abcd" not in str(shown)  # the server's own wording (and the password) is never shown


async def test_other_clinics_and_account_mails_stay_on_the_platform(
    client_factory: ClientFactory, outbox: Outbox, clinic_box: InMemoryEmailSender
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(URL, json=GMAIL)
    other = await _owner(client_factory, outbox, "other@example.com", "Other Clinic")
    platform = InMemoryEmailSender()
    router = org_mail.RoutingEmailSender(platform)
    await router.send(
        EmailMessage(to="a@example.com", subject="B", body="x", organization_id=await org_id(other))  # type: ignore[arg-type]
    )
    await router.send(EmailMessage(to="b@example.com", subject="Reset", body="x"))
    assert len(platform.outbox) == 2 and clinic_box.outbox == []


async def test_removing_it_goes_back_to_the_platform_address(
    client_factory: ClientFactory, outbox: Outbox, clinic_box: InMemoryEmailSender
) -> None:
    owner = await _owner(client_factory, outbox)
    await owner.put(URL, json=GMAIL)
    org = await org_id(owner)
    assert (await owner.delete(URL)).status_code == 204
    assert (await owner.get(URL)).json() is None
    platform = InMemoryEmailSender()
    await org_mail.RoutingEmailSender(platform).send(
        EmailMessage(to="p@example.com", subject="Hi", body="x", organization_id=org)  # type: ignore[arg-type]
    )
    assert len(platform.outbox) == 1 and clinic_box.outbox == []


async def test_the_test_email_goes_to_the_signed_in_user_through_the_clinic_account_only(
    client_factory: ClientFactory,
    outbox: Outbox,
    clinic_box: InMemoryEmailSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    owner = await _owner(client_factory, outbox)
    assert (await owner.post(f"{URL}/test")).status_code == 404  # nothing set up yet
    await owner.put(URL, json=GMAIL)
    outbox.clear()

    ok = (await owner.post(f"{URL}/test")).json()
    assert ok == {"ok": True, "sent_to": "owner@example.com", "error": None}
    assert [m.to for m in clinic_box.outbox] == ["owner@example.com"]
    assert (await owner.get(URL)).json()["status"] == "ok"

    async def refuse(message: EmailMessage) -> None:
        raise ConnectionRefusedError

    monkeypatch.setattr(clinic_box, "send", refuse)
    failed = (await owner.post(f"{URL}/test")).json()
    assert failed["ok"] is False and "connect" in failed["error"].lower()
    assert outbox == []  # a test never falls back, or it would hide the problem


async def test_clinic_mails_carry_the_clinic_id(
    client_factory: ClientFactory, outbox: Outbox
) -> None:
    owner = await _owner(client_factory, outbox)
    outbox.clear()
    await owner.post(
        "/api/v1/organizations/me/invitations", json={"email": "new@example.com", "role": "doctor"}
    )
    [invite] = [m for m in outbox if m.to == "new@example.com"]
    assert str(invite.organization_id) == await org_id(owner)


async def test_saving_a_password_needs_an_encryption_key_outside_development(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    live = get_settings().model_copy(
        update={"environment": "production", "secrets_encryption_key": None}
    )
    monkeypatch.setattr(secrets, "get_settings", lambda: live)
    with pytest.raises(AppError) as refused:
        secrets.encrypt("pw")
    assert refused.value.status_code == 503


@pytest.mark.parametrize(
    ("error", "words"),
    [
        (smtplib.SMTPServerDisconnected("Connection unexpectedly closed"), "connect"),
        (smtplib.SMTPConnectError(421, b"busy"), "connect"),
        (TimeoutError(), "connect"),
        (smtplib.SMTPAuthenticationError(535, b"bad"), "app password"),
        (smtplib.SMTPSenderRefused(553, b"no", "a@b.example"), "sender"),
        (smtplib.SMTPDataError(554, b"spam"), "returned an error"),
    ],
)
def test_each_failure_gets_a_fixed_plain_sentence(error: Exception, words: str) -> None:
    assert words in org_mail.explain(error).lower()
