import uuid

import pytest

from app.integrations.messaging.email import EmailMessage
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import ClientFactory, local_start, make_salon
from tests.portal_helpers import patient_url, sign_in, visit


@pytest.fixture
async def clinic(client_factory: ClientFactory) -> Clinic:
    return await build_dental_clinic(client_factory())


async def test_a_patient_cannot_change_another_patients_visit(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    alice, bob = client_factory(), client_factory()
    await sign_in(alice, clinic.slug, outbox, "alice@example.com")
    await sign_in(bob, clinic.slug, outbox, "bob@example.com")
    booked = (
        await alice.post(
            patient_url(clinic.slug),
            json=visit(clinic, "root_canal", local_start(days_until(TUESDAY), 12), "shah"),
        )
    ).json()

    stranger = uuid.uuid4()
    for verb, body in (
        ("cancel", {}),
        ("reschedule", {"start_at": local_start(days_until(TUESDAY), 15).isoformat()}),
    ):
        mine = await bob.post(
            patient_url(clinic.slug, f"appointments/{booked['id']}/{verb}"), json=body
        )
        nothing = await bob.post(
            patient_url(clinic.slug, f"appointments/{stranger}/{verb}"), json=body
        )
        assert mine.status_code == nothing.status_code == 404
        assert mine.json() == nothing.json()  # indistinguishable from "does not exist"
    assert (await bob.get(patient_url(clinic.slug))).json() == []
    still = (await alice.get(patient_url(clinic.slug))).json()
    assert [a["status"] for a in still] == ["confirmed"]


async def test_a_patient_of_one_clinic_sees_nothing_of_another_clinics_visits(
    clinic: Clinic, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    other_owner = client_factory()
    await make_salon(other_owner, email="y@example.com", org="Clinic Y")
    await other_owner.post("/api/v1/receptionist/publish")
    slug_y = (await other_owner.get("/api/v1/organizations/me")).json()["slug"]

    patient = client_factory()
    await sign_in(patient, clinic.slug, outbox)
    await patient.post(
        patient_url(clinic.slug),
        json=visit(clinic, "root_canal", local_start(days_until(TUESDAY), 12), "shah"),
    )
    await sign_in(patient, slug_y, outbox)  # same email, other clinic
    assert (await patient.get(patient_url(slug_y))).json() == []
    assert len((await patient.get(patient_url(clinic.slug))).json()) == 1
