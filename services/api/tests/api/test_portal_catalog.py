import pytest

from tests.api.test_dental_clinic_scenarios import SATURDAY, SUNDAY, TUESDAY, days_until
from tests.dental_clinic import DOCTORS, Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_day, make_salon


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


def portal(clinic: Clinic, path: str) -> str:
    return f"/api/v1/public/{clinic.slug}/{path}"


async def test_catalog_lists_active_services_and_doctors_without_private_data(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    visitor = client_factory()
    response = await visitor.get(portal(clinic, "catalog"))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["clinic"] == {"name": "Smile Dental Clinic", "timezone": "Asia/Kolkata"}
    assert {s["name"] for s in body["services"]} >= {"Root Canal Treatment", "Teeth Cleaning"}
    assert {d["name"] for d in body["doctors"]} == {spec[0] for spec in DOCTORS.values()}
    assert "email" not in response.text and "notes" not in response.text


async def test_working_weekdays_match_each_doctors_schedule(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    body = (await client_factory().get(portal(clinic, "catalog"))).json()
    weekdays = {d["id"]: d["working_weekdays"] for d in body["doctors"]}
    assert weekdays[clinic.doctors["rao"]] == [0, 1, 2, 3, 4]
    assert weekdays[clinic.doctors["shah"]] == [1, 3, 5]
    shah = next(d for d in body["doctors"] if d["id"] == clinic.doctors["shah"])
    assert clinic.services["root_canal"] in shah["service_ids"]
    assert clinic.services["cleaning"] not in shah["service_ids"]


async def test_deactivated_doctors_and_services_are_not_listed(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    await clinic.client.patch(f"/api/v1/staff/{clinic.doctors['mehta']}", json={"is_active": False})
    await clinic.client.patch(
        f"/api/v1/services/{clinic.services['braces']}", json={"is_active": False}
    )
    body = (await client_factory().get(portal(clinic, "catalog"))).json()
    assert "Dr Arjun Mehta" not in {d["name"] for d in body["doctors"]}
    assert "Braces Adjustment" not in {s["name"] for s in body["services"]}


async def test_availability_hides_days_off_and_matches_the_doctors_hours(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    visitor = client_factory()
    params = {"service_id": clinic.services["root_canal"], "date": local_day(days_until(TUESDAY))}
    slots = (await visitor.get(portal(clinic, "availability"), params=params)).json()
    assert slots and {s["staff_id"] for s in slots} == {clinic.doctors["shah"]}
    sunday = {**params, "date": local_day(days_until(SUNDAY))}
    assert (await visitor.get(portal(clinic, "availability"), params=sunday)).json() == []
    saturday = {
        **params,
        "date": local_day(days_until(SATURDAY)),
        "staff_id": clinic.doctors["rao"],
    }
    assert (await visitor.get(portal(clinic, "availability"), params=saturday)).json() == []


async def test_availability_never_offers_a_time_inside_the_lead_time(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    from datetime import UTC, datetime, timedelta

    params = {"service_id": clinic.services["consultation"], "date": local_day(0)}
    slots = (await client_factory().get(portal(clinic, "availability"), params=params)).json()
    soon = datetime.now(UTC) + timedelta(minutes=60)
    assert all(datetime.fromisoformat(s["start_at"]) >= soon for s in slots)


async def test_availability_rejects_a_service_of_another_clinic(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    other_owner = client_factory()
    other = await make_salon(other_owner, email="other@example.com", org="Other Salon")
    params = {"service_id": other.service_id, "date": local_day(3)}
    r = await client_factory().get(portal(clinic, "availability"), params=params)
    assert r.status_code == 404


async def test_faqs_and_contact_come_from_the_clinic(
    clinic: Clinic, client_factory: ClientFactory
) -> None:
    branch = (await clinic.client.get("/api/v1/locations")).json()[0]
    await clinic.client.patch(
        f"/api/v1/locations/{branch['id']}",
        json={"phone": "+91 98765 00000", "email": "hello@smile.example", "address": "12 MG Road"},
    )
    visitor = client_factory()
    faqs = (await visitor.get(portal(clinic, "faqs"))).json()
    assert {"question": "Is there parking?"}.items() <= next(
        f for f in faqs if f["question"] == "Is there parking?"
    ).items()
    assert "basement" in next(f for f in faqs if f["question"] == "Is there parking?")["answer"]

    contact = (await visitor.get(portal(clinic, "contact"))).json()
    assert contact["phone"] == "+91 98765 00000" and contact["email"] == "hello@smile.example"
    assert contact["address"] == "12 MG Road"
    monday = next(h for h in contact["hours"] if h["weekday"] == 0)
    assert monday["spans"][0]["start"] == "09:00" and monday["spans"][-1]["end"] == "21:00"
    assert next(h for h in contact["hours"] if h["weekday"] == 6)["spans"] == []  # Sunday closed


async def test_an_unpublished_clinic_has_no_public_pages(client_factory: ClientFactory) -> None:
    owner, visitor = client_factory(), client_factory()
    await make_salon(owner)
    slug = (await owner.get("/api/v1/organizations/me")).json()["slug"]
    for path in ("catalog", "faqs", "contact"):
        assert (await visitor.get(f"/api/v1/public/{slug}/{path}")).status_code == 404
