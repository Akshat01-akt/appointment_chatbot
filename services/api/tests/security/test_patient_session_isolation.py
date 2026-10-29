from app.integrations.messaging.email import EmailMessage
from tests.chat_helpers import published_salon, slug_of
from tests.helpers import ClientFactory, make_salon
from tests.portal_helpers import sign_in


async def test_a_session_of_one_clinic_is_signed_out_on_another(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner_x, owner_y, visitor = client_factory(), client_factory(), client_factory()
    await published_salon(owner_x)
    await make_salon(owner_y, email="y@example.com", org="Clinic Y")
    await owner_y.post("/api/v1/receptionist/publish")
    slug_x, slug_y = await slug_of(owner_x), await slug_of(owner_y)
    assert slug_x != slug_y

    await sign_in(visitor, slug_x, outbox)
    token = next(c.value for c in visitor.cookies.jar if c.name == f"patient_{slug_x}")
    assert token

    replay = client_factory()
    replay.cookies.set(f"patient_{slug_y}", token, path=f"/api/v1/public/{slug_y}")
    assert (await replay.get(f"/api/v1/public/{slug_y}/patient/me")).status_code == 401
    assert (await visitor.get(f"/api/v1/public/{slug_x}/patient/me")).status_code == 200


async def test_a_patient_session_is_not_a_staff_session(
    client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    owner, visitor = client_factory(), client_factory()
    await published_salon(owner)
    slug = await slug_of(owner)
    await sign_in(visitor, slug, outbox)
    assert (await visitor.get("/api/v1/appointments")).status_code == 401
    assert (await visitor.get("/api/v1/organizations/me")).status_code == 401
