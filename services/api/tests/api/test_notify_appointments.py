import asyncio
import re
import time
import uuid
from dataclasses import dataclass

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.core.security import hash_password
from app.db.session import get_engine
from app.integrations.messaging.email import EmailMessage, InMemoryEmailSender, get_email_sender
from app.models.booking import Customer
from app.models.location import Location
from app.models.notification import Notification, NotificationKind
from app.models.organization import DoctorGrant, Membership, MembershipLocation
from app.models.scheduling import Staff
from app.models.user import User, UserStatus
from app.repositories.notifications import NotificationRepository
from app.services import staff_notifications
from tests.api.test_dental_clinic_scenarios import TUESDAY, days_until
from tests.dental_clinic import Clinic, build_dental_clinic
from tests.helpers import PASSWORD, ClientFactory, local_start
from tests.portal_helpers import PATIENT, patient_url, sign_in, visit

OWNER = "owner@smile-dental.example"


@dataclass
class Team:
    clinic: Clinic
    users: dict[str, uuid.UUID]
    main: uuid.UUID
    other_branch: uuid.UUID


async def _user(db: AsyncSession, email: str, **fields: object) -> User:
    user = User(email=email, full_name=email, password_hash=hash_password(PASSWORD), **fields)
    db.add(user)
    await db.flush()
    return user


@pytest.fixture
async def team(client_factory: ClientFactory, outbox: list[EmailMessage]) -> Team:
    clinic = await build_dental_clinic(client_factory())
    shah = uuid.UUID(clinic.doctors["shah"])
    org = uuid.UUID(clinic.org_id)
    users: dict[str, uuid.UUID] = {}
    async with AsyncSession(get_engine(), expire_on_commit=False) as db:
        owner = (await db.execute(select(User).where(User.email == OWNER))).scalar_one()
        users["owner"] = owner.id
        main = (
            await db.execute(select(Location).where(Location.organization_id == org))
        ).scalar_one()
        other = Location(organization_id=org, name="Annex", timezone="Asia/Kolkata")
        db.add(other)
        await db.flush()

        async def member(name: str, role: Role, *, staff: uuid.UUID | None = None) -> Membership:
            user = await _user(db, f"{name}@smile-dental.example")
            users[name] = user.id
            m = Membership(user_id=user.id, organization_id=org, role=role, staff_id=staff)
            db.add(m)
            await db.flush()
            return m

        await member("doctor", Role.DOCTOR, staff=shah)
        granted = await member("granted", Role.RECEPTIONIST)
        db.add(DoctorGrant(membership_id=granted.id, staff_id=shah, organization_id=org))
        db.add(
            MembershipLocation(membership_id=granted.id, location_id=main.id, organization_id=org)
        )
        await member("ungranted", Role.RECEPTIONIST)
        annex = await member("annex", Role.RECEPTIONIST)
        db.add(DoctorGrant(membership_id=annex.id, staff_id=shah, organization_id=org))
        db.add(
            MembershipLocation(membership_id=annex.id, location_id=other.id, organization_id=org)
        )
        await db.commit()
        main_id, other_id = main.id, other.id
    outbox.clear()  # drop the sign-up verification mail
    return Team(clinic, users, main_id, other_id)


async def _rows(*, kind: str | None = None) -> list[Notification]:
    async with AsyncSession(get_engine()) as db:
        query = select(Notification)
        if kind:
            query = query.where(Notification.kind == kind)
        return list((await db.execute(query)).scalars())


def _who(rows: list[Notification], team: Team) -> set[str]:
    names = {v: k for k, v in team.users.items()}
    return {names.get(r.user_id, "stranger") for r in rows}


def _staff_mail(outbox: list[EmailMessage]) -> list[EmailMessage]:
    return [m for m in outbox if m.to != PATIENT]


async def _patient_books(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage], **extra: object
) -> dict[str, str]:
    patient = client_factory()
    await sign_in(patient, team.clinic.slug, outbox)
    r = await patient.post(
        patient_url(team.clinic.slug),
        json=visit(
            team.clinic, "root_canal", local_start(days_until(TUESDAY), 12), "shah", **extra
        ),
    )
    assert r.status_code == 201, r.text
    body: dict[str, str] = r.json()
    return body


async def _login(client_factory: ClientFactory, name: str) -> AsyncClient:
    client = client_factory()
    r = await client.post(
        "/api/v1/auth/login", json={"email": f"{name}@smile-dental.example", "password": PASSWORD}
    )
    assert r.status_code == 200, r.text
    return client


async def test_patient_booking_notifies_doctor_owner_and_granted_receptionist(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await _patient_books(team, client_factory, outbox)
    rows = await _rows(kind=NotificationKind.APPOINTMENT_BOOKED)
    assert _who(rows, team) == {"doctor", "owner", "granted"}
    assert len(rows) == 3
    assert {m.to for m in _staff_mail(outbox)} == {
        "doctor@smile-dental.example",
        OWNER,
        "granted@smile-dental.example",
    }
    assert all("/dashboard/calendar" in m.body for m in _staff_mail(outbox))
    assert all("Smile Dental Clinic" in m.subject for m in _staff_mail(outbox))


async def test_other_clinics_never_hear_about_it(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await build_dental_clinic(
        client_factory(), email="owner@rival.example", organization_name="Rival"
    )
    outbox.clear()
    await _patient_books(team, client_factory, outbox)
    assert "owner@rival.example" not in {m.to for m in outbox}
    assert _who(await _rows(), team) == {"doctor", "owner", "granted"}  # positive control
    assert "stranger" not in _who(await _rows(), team)


async def test_receptionist_rescheduling_does_not_notify_themselves(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    booked = await _patient_books(team, client_factory, outbox)
    outbox.clear()
    receptionist = await _login(client_factory, "granted")
    r = await receptionist.post(
        f"/api/v1/appointments/{booked['id']}/reschedule",
        json={"start_at": local_start(days_until(TUESDAY), 15).isoformat()},
    )
    assert r.status_code == 200, r.text
    rows = await _rows(kind=NotificationKind.APPOINTMENT_RESCHEDULED)
    assert _who(rows, team) == {"doctor", "owner"}
    assert {m.to for m in _staff_mail(outbox)} == {"doctor@smile-dental.example", OWNER}
    assert "3:00 PM" in rows[0].body


async def test_doctor_cancelling_their_own_appointment_is_not_notified(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    booked = await _patient_books(team, client_factory, outbox)
    outbox.clear()
    doctor = await _login(client_factory, "doctor")
    r = await doctor.post(f"/api/v1/appointments/{booked['id']}/cancel", json={})
    assert r.status_code == 200, r.text
    rows = await _rows(kind=NotificationKind.APPOINTMENT_CANCELLED)
    assert _who(rows, team) == {"owner", "granted"}
    assert "doctor@smile-dental.example" not in {m.to for m in outbox}


async def _unlink_doctor(team: Team, email: str | None) -> None:
    async with AsyncSession(get_engine()) as db:
        await db.execute(
            update(Membership).where(Membership.staff_id.is_not(None)).values(staff_id=None)
        )
        await db.execute(
            update(Staff)
            .where(Staff.id == uuid.UUID(team.clinic.doctors["shah"]))
            .values(email=email)
        )
        await db.commit()


async def test_doctor_without_login_but_with_staff_email_gets_only_the_email(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await _unlink_doctor(team, "shah@smile-dental.example")
    await _patient_books(team, client_factory, outbox)
    assert "shah@smile-dental.example" in {m.to for m in outbox}
    assert "stranger" not in _who(await _rows(), team)
    assert "doctor" not in _who(await _rows(), team)


async def test_doctor_with_no_login_and_no_email_gets_nothing_and_no_error(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await _unlink_doctor(team, None)
    await _patient_books(team, client_factory, outbox)
    assert _who(await _rows(), team) == {"owner", "granted"}


async def test_booking_outside_a_receptionists_branch_or_grant_is_not_shared_with_them(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await _patient_books(team, client_factory, outbox)
    who = _who(await _rows(), team)
    assert {"doctor", "owner", "granted"} <= who  # positive control
    assert not who & {"ungranted", "annex"}


STAFF_MAIL = {"doctor@smile-dental.example", OWNER, "granted@smile-dental.example"}


async def _book_move_cancel(team: Team, patient: AsyncClient) -> None:
    """Book, reschedule and cancel as a patient; each must succeed whatever happens to staff mail."""
    day = days_until(TUESDAY)
    r = await patient.post(
        patient_url(team.clinic.slug),
        json=visit(team.clinic, "root_canal", local_start(day, 12), "shah"),
    )
    assert r.status_code == 201, r.text
    booked = r.json()
    assert booked["id"] and booked["status"] == "confirmed" and booked["service_name"]
    moved = await patient.post(
        patient_url(team.clinic.slug, f"appointments/{booked['id']}/reschedule"),
        json={"start_at": local_start(day, 15).isoformat()},
    )
    assert moved.status_code == 200, moved.text
    assert moved.json()["id"] == booked["id"] and moved.json()["service_name"]
    cancelled = await patient.post(
        patient_url(team.clinic.slug, f"appointments/{booked['id']}/cancel"), json={}
    )
    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled" and cancelled.json()["service_name"]


async def test_a_failing_mail_sender_neither_fails_the_action_nor_loses_the_bell_rows(
    team: Team,
    client_factory: ClientFactory,
    outbox: list[EmailMessage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    patient = client_factory()
    await sign_in(patient, team.clinic.slug, outbox)
    sender = get_email_sender()
    assert isinstance(sender, InMemoryEmailSender)
    attempts: list[str] = []

    async def broken(message: EmailMessage) -> None:
        attempts.append(message.to)
        raise ConnectionError("smtp down")

    monkeypatch.setattr(sender, "send", broken)
    await _book_move_cancel(team, patient)
    # Three events, each tried for all three staff addresses.
    assert sorted(a for a in attempts if a in STAFF_MAIL) == sorted(list(STAFF_MAIL) * 3)
    for kind in (
        NotificationKind.APPOINTMENT_BOOKED,
        NotificationKind.APPOINTMENT_RESCHEDULED,
        NotificationKind.APPOINTMENT_CANCELLED,
    ):
        assert _who(await _rows(kind=kind), team) == {"doctor", "owner", "granted"}


async def test_failing_bell_insert_does_not_break_booking_reschedule_or_cancel(
    team: Team,
    client_factory: ClientFactory,
    outbox: list[EmailMessage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    patient = client_factory()
    await sign_in(patient, team.clinic.slug, outbox)

    async def broken(self: NotificationRepository, rows: list[Notification]) -> None:
        raise RuntimeError("insert failed")

    monkeypatch.setattr(NotificationRepository, "add_many", broken)
    outbox.clear()
    await _book_move_cancel(team, patient)
    assert await _rows() == []
    # The rows failed but mail is still tried, once per event per person.
    assert [m.to for m in outbox].count(OWNER) == 3


async def test_a_hanging_mail_server_is_cut_off_and_the_rows_exist(
    team: Team,
    client_factory: ClientFactory,
    outbox: list[EmailMessage],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    patient = client_factory()
    await sign_in(patient, team.clinic.slug, outbox)
    sender = get_email_sender()
    assert isinstance(sender, InMemoryEmailSender)
    original = sender.send

    async def hang(message: EmailMessage) -> None:
        if message.to in STAFF_MAIL:
            await asyncio.sleep(30)
        await original(message)

    monkeypatch.setattr(sender, "send", hang)
    monkeypatch.setattr(staff_notifications, "EMAIL_TIMEOUT_SECONDS", 0.2)
    started = time.monotonic()
    r = await patient.post(
        patient_url(team.clinic.slug),
        json=visit(team.clinic, "root_canal", local_start(days_until(TUESDAY), 12), "shah"),
    )
    assert r.status_code == 201
    assert time.monotonic() - started < 5  # 3 x 0.2 s of cut-off mail, not 3 x 30 s
    assert _who(await _rows(kind=NotificationKind.APPOINTMENT_BOOKED), team) == {
        "doctor",
        "owner",
        "granted",
    }


async def test_a_staff_member_booking_is_skipped_as_the_actor(
    team: Team, outbox: list[EmailMessage]
) -> None:
    clinic = team.clinic
    r = await clinic.client.post(
        "/api/v1/appointments",
        json=clinic.booking(
            "root_canal", local_start(days_until(TUESDAY), 12), staff_id=clinic.doctors["shah"]
        ),
    )
    assert r.status_code == 201, r.text
    rows = await _rows(kind=NotificationKind.APPOINTMENT_BOOKED)
    assert _who(rows, team) == {"doctor", "granted"}
    assert OWNER not in {m.to for m in outbox}


async def test_hostile_patient_names_cannot_inject_headers_or_blow_the_limits(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    # The API rejects such names, so plant them straight in the database (old or imported data).
    clinic = team.clinic
    day = days_until(TUESDAY)
    hostile = {
        "a@example.com": "Priya\r\nBcc: attacker@example.com\u2028Subject: pwned",
        "b@example.com": "N" * 200,
    }
    for hour, email in ((12, "a@example.com"), (15, "b@example.com")):
        r = await clinic.client.post(
            "/api/v1/appointments",
            json=clinic.booking(
                "root_canal",
                local_start(day, hour),
                staff_id=clinic.doctors["shah"],
                customer={"name": "Plain", "email": email, "consent": True},
            ),
        )
        assert r.status_code == 201, r.text
        async with AsyncSession(get_engine()) as db:
            await db.execute(
                update(Customer).where(Customer.email == email).values(name=hostile[email])
            )
            await db.commit()
        moved = await clinic.client.post(
            f"/api/v1/appointments/{r.json()['id']}/reschedule",
            json={"start_at": local_start(day + 2, hour).isoformat()},
        )
        assert moved.status_code == 200, moved.text
        assert moved.json()["service_name"]
    rows = await _rows(kind=NotificationKind.APPOINTMENT_RESCHEDULED)
    assert len(rows) == 4
    for row in rows:
        for text in (row.title, row.body):
            assert not re.search(r"[\r\n\u2028\u2029]", text)
        assert len(row.title) <= 200 and len(row.body) <= 1000
    staff_mails = [m for m in outbox if m.to in STAFF_MAIL]
    assert staff_mails
    for mail in staff_mails:
        assert not re.search(r"[\r\n\u2028\u2029]", mail.subject)
        assert len(mail.subject) <= 260
        for line in mail.body.splitlines():
            assert not line.startswith(("Bcc:", "Subject:"))


async def test_inactive_user_gets_nothing(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    async with AsyncSession(get_engine()) as db:
        await db.execute(
            update(User).where(User.id == team.users["granted"]).values(status=UserStatus.SUSPENDED)
        )
        await db.commit()
    await _patient_books(team, client_factory, outbox)
    assert _who(await _rows(), team) == {"doctor", "owner"}
    assert "granted@smile-dental.example" not in {m.to for m in outbox}


async def test_text_has_names_service_doctor_time_and_branch_but_no_health_detail(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    await _patient_books(team, client_factory, outbox, notes="I have chest pain")
    rows = await _rows()
    assert rows
    for text in [r.title + " " + r.body for r in rows] + [
        m.subject + " " + m.body for m in _staff_mail(outbox)
    ]:
        assert "chest pain" not in text.lower() and "I have" not in text
    body = rows[0].body
    for part in ("Priya Nair", "Root Canal Treatment", "Dr Vikram Shah", "12:00 PM", "Main"):
        assert part in body
    assert "Priya Nair" in rows[0].title
    assert len(rows[0].title) <= 200 and len(body) <= 1000


async def test_one_event_never_makes_two_rows_for_the_same_user(
    team: Team, client_factory: ClientFactory, outbox: list[EmailMessage]
) -> None:
    # The owner's login is also the doctor's login: still one row and one email.
    async with AsyncSession(get_engine()) as db:
        await db.execute(
            update(Membership).where(Membership.staff_id.is_not(None)).values(staff_id=None)
        )
        await db.execute(
            update(Membership)
            .where(Membership.user_id == team.users["owner"])
            .values(staff_id=uuid.UUID(team.clinic.doctors["shah"]))
        )
        await db.commit()
    await _patient_books(team, client_factory, outbox)
    rows = await _rows()
    assert len(rows) == len({r.user_id for r in rows})
    assert [m.to for m in outbox].count(OWNER) == 1


async def test_clean_collapses_whitespace_and_caps_length() -> None:
    assert staff_notifications.clean("  a\r\nb\t c\x00d  ") == "a b c d"
    assert len(staff_notifications.clean("N" * 5000)) == 120
