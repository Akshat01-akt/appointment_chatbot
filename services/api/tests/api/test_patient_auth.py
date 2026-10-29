from httpx import AsyncClient

from app.integrations.messaging.email import EmailMessage
from tests.chat_helpers import published_salon, slug_of
from tests.helpers import ClientFactory, make_salon
from tests.portal_helpers import PATIENT, code_for, execute, sign_in


async def _clinic(owner: AsyncClient) -> str:
    await published_salon(owner)
    return await slug_of(owner)


async def test_code_is_emailed_and_signs_the_patient_in(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner, visitor = client_factory(), client_factory()
    slug = await _clinic(owner)

    anonymous = await visitor.get(f"/api/v1/public/{slug}/patient/me")
    assert anonymous.status_code == 401 and anonymous.json()["error"]["code"] == "not_signed_in"

    await sign_in(visitor, slug, outbox)
    cookie = [c for c in visitor.cookies.jar if c.name == f"patient_{slug}"]
    assert cookie and cookie[0].has_nonstandard_attr("HttpOnly")
    me = await visitor.get(f"/api/v1/public/{slug}/patient/me")
    assert me.status_code == 200 and me.json()["email"] == PATIENT

    assert (await visitor.post(f"/api/v1/public/{slug}/patient/logout")).status_code == 204
    assert (await visitor.get(f"/api/v1/public/{slug}/patient/me")).status_code == 401


async def test_known_and_unknown_emails_get_the_same_response(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner, visitor = client_factory(), client_factory()
    slug = await _clinic(owner)
    for email in ("owner@example.com", "nobody@example.com"):  # the owner's address exists
        r = await visitor.post(f"/api/v1/public/{slug}/patient/otp", json={"email": email})
        assert r.status_code == 204 and r.content == b""


async def test_wrong_code_five_times_locks_the_code(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner, visitor = client_factory(), client_factory()
    slug = await _clinic(owner)
    await visitor.post(f"/api/v1/public/{slug}/patient/otp", json={"email": PATIENT})
    right = code_for(outbox, PATIENT)
    wrong = "000000" if right != "000000" else "111111"
    for _ in range(5):
        r = await visitor.post(
            f"/api/v1/public/{slug}/patient/verify", json={"email": PATIENT, "code": wrong}
        )
        assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_code"
    locked = await visitor.post(
        f"/api/v1/public/{slug}/patient/verify", json={"email": PATIENT, "code": right}
    )
    assert locked.status_code == 429 and locked.json()["error"]["code"] == "too_many_attempts"
    assert (await visitor.get(f"/api/v1/public/{slug}/patient/me")).status_code == 401


async def test_code_is_single_use_and_expires(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner, visitor, other = client_factory(), client_factory(), client_factory()
    slug = await _clinic(owner)
    await sign_in(visitor, slug, outbox)
    used = code_for(outbox, PATIENT)
    again = await other.post(
        f"/api/v1/public/{slug}/patient/verify", json={"email": PATIENT, "code": used}
    )
    assert again.status_code == 400  # already used

    await other.post(f"/api/v1/public/{slug}/patient/otp", json={"email": "late@example.com"})
    late = code_for(outbox, "late@example.com")
    await execute("UPDATE patient_otps SET expires_at = now() - interval '1 minute'")
    expired = await other.post(
        f"/api/v1/public/{slug}/patient/verify", json={"email": "late@example.com", "code": late}
    )
    assert expired.status_code == 400 and expired.json()["error"]["code"] == "invalid_code"


async def test_resend_within_sixty_seconds_is_refused(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner, visitor = client_factory(), client_factory()
    slug = await _clinic(owner)
    first = await visitor.post(f"/api/v1/public/{slug}/patient/otp", json={"email": PATIENT})
    second = await visitor.post(f"/api/v1/public/{slug}/patient/otp", json={"email": PATIENT})
    assert first.status_code == 204
    assert second.status_code == 429 and second.json()["error"]["code"] == "code_recently_sent"
    await execute("UPDATE patient_otps SET created_at = now() - interval '61 seconds'")
    assert (
        await visitor.post(f"/api/v1/public/{slug}/patient/otp", json={"email": PATIENT})
    ).status_code == 204


async def test_an_unpublished_clinic_has_no_patient_sign_in(client_factory: ClientFactory) -> None:
    owner, visitor = client_factory(), client_factory()
    await make_salon(owner)  # registered but never published
    slug = await slug_of(owner)
    r = await visitor.post(f"/api/v1/public/{slug}/patient/otp", json={"email": PATIENT})
    assert r.status_code == 404
    assert (await visitor.get("/api/v1/public/nope/patient/me")).status_code == 404


async def test_a_code_that_was_already_used_does_not_block_asking_for_another(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner, laptop, phone = client_factory(), client_factory(), client_factory()
    slug = await _clinic(owner)
    await sign_in(laptop, slug, outbox)  # the code from a moment ago is spent
    again = await phone.post(f"/api/v1/public/{slug}/patient/otp", json={"email": PATIENT})
    assert again.status_code == 204  # signing in on a second device must not wait a minute
    await phone.post(
        f"/api/v1/public/{slug}/patient/verify",
        json={"email": PATIENT, "code": code_for(outbox, PATIENT)},
    )
    assert (await phone.get(f"/api/v1/public/{slug}/patient/me")).status_code == 200
