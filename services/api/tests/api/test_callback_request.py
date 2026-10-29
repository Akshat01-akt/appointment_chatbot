import pytest

from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, make_salon

VALID = {"name": "Rohan Gupta", "phone": "+91 98765 43210", "consent": True}


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


def url(clinic: Clinic) -> str:
    return f"/api/v1/public/{clinic.slug}/callback-request"


async def test_a_callback_request_appears_in_the_staff_inbox(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    r = await client_factory().post(
        url(clinic),
        json={
            **VALID,
            "email": "rohan@example.com",
            "message": "Tooth pain",
            "preferred_time": "after 5 pm",
        },
    )
    assert r.status_code == 202 and r.json()["reference"]

    inbox = (
        await clinic.client.get("/api/v1/conversations", params={"status_filter": "human"})
    ).json()
    assert len(inbox) == 1
    assert (
        inbox[0]["customer_name"] == "Rohan Gupta"
        and inbox[0]["handoff_reason"] == "Call-back request"
    )
    detail = (await clinic.client.get(f"/api/v1/conversations/{inbox[0]['id']}")).json()
    text = str(detail)
    assert "+91 98765 43210" in text and "Tooth pain" in text and "after 5 pm" in text


async def test_a_callback_needs_consent_a_name_and_a_phone(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    visitor = client_factory()
    for bad in (
        {**VALID, "consent": False},
        {**VALID, "phone": ""},
        {**VALID, "name": ""},
        {k: v for k, v in VALID.items() if k != "phone"},
    ):
        assert (await visitor.post(url(clinic), json=bad)).status_code == 422, bad
    assert (await clinic.client.get("/api/v1/conversations")).json() == []


async def test_an_oversized_request_is_rejected(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    r = await client_factory().post(url(clinic), json={**VALID, "message": "x" * 5000})
    assert r.status_code == 422
    assert (await clinic.client.get("/api/v1/conversations")).json() == []


async def test_repeated_requests_are_rate_limited(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    visitor = client_factory()
    codes = [(await visitor.post(url(clinic), json=VALID)).status_code for _ in range(7)]
    assert codes[:5] == [202] * 5 and set(codes[5:]) == {429}


async def test_a_callback_goes_only_to_its_own_clinic(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    other = client_factory()
    await make_salon(other, email="other@example.com", org="Other Salon")
    await client_factory().post(url(clinic), json=VALID)
    assert (await other.get("/api/v1/conversations")).json() == []


async def test_an_unpublished_clinic_takes_no_callbacks(client_factory: ClientFactory) -> None:
    owner = client_factory()
    await make_salon(owner)
    slug = (await owner.get("/api/v1/organizations/me")).json()["slug"]
    assert (
        await client_factory().post(f"/api/v1/public/{slug}/callback-request", json=VALID)
    ).status_code == 404
