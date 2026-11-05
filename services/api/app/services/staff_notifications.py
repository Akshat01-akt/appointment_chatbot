"""Tell clinic staff about things that happen: a bell row per person and a best-effort email.

Never put health detail here (symptoms, intake answers, booking notes, chat text): only names,
service, doctor, time and branch.
"""

import asyncio
import re
import time
import uuid
from collections.abc import Iterable
from zoneinfo import ZoneInfo

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.permissions import Role
from app.integrations.messaging.email import EmailMessage, get_email_sender
from app.models.booking import Appointment, Customer
from app.models.location import Location
from app.models.notification import Notification, NotificationKind
from app.models.organization import Membership, Organization
from app.models.scheduling import Service, Staff
from app.models.user import User, UserStatus
from app.repositories.notifications import NotificationRepository
from app.services.access import build_scope
from app.services.notifications import _clock
from app.services.push import push_to_users

log = structlog.get_logger()

CALENDAR_LINK = "/dashboard/calendar"
_TITLE_MAX = 200
_BODY_MAX = 1000
_FIELD_MAX = 120
EMAIL_TIMEOUT_SECONDS = 8.0  # one mail may not take longer than this
EMAIL_BUDGET_SECONDS = 20.0  # after this much mail time per event, the rest are skipped
_SPACES = re.compile(r"[\s\x00-\x1f\x7f-\x9f\u2028\u2029]+")
_ADMIN_ROLES = (Role.OWNER, Role.CLINIC_ADMIN, Role.BRANCH_ADMIN, Role.RECEPTIONIST)


def clean(text: str, limit: int = _FIELD_MAX) -> str:
    """One line of plain text: whitespace, control and line-separator characters become a space."""
    return _SPACES.sub(" ", text).strip()[:limit].strip()


async def notify_users(
    db: AsyncSession,
    org_id: uuid.UUID,
    user_ids: Iterable[uuid.UUID],
    *,
    kind: str,
    title: str,
    body: str,
    link: str,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    actor_user_id: uuid.UUID | None = None,
    extra_emails: Iterable[str] = (),
    email: bool = True,
    push_title: str | None = None,
    push_body: str = "Open the app to see the details.",
) -> None:
    """One bell row per active member of the clinic (not the actor), then one email each.

    The rows go in under a savepoint and are committed before any email, so a failure never
    rolls back the caller's session (their objects stay usable) and no transaction or lock is
    held during mail. Everything mail needs is read into plain values first. Never raises.
    """
    title, body = clean(title, _TITLE_MAX), body[:_BODY_MAX]
    addresses: dict[str, None] = {}
    notified: list[uuid.UUID] = []
    org_name = "Your clinic"
    try:
        org = await db.get(Organization, org_id)
        if org is not None:
            org_name = clean(org.name)
        wanted = set(user_ids) - {actor_user_id}
        users = (
            (
                await db.execute(
                    select(User)
                    .join(Membership, Membership.user_id == User.id)
                    .where(
                        User.id.in_(wanted),
                        User.status == UserStatus.ACTIVE,
                        Membership.organization_id == org_id,
                    )
                    .distinct()
                )
            )
            .scalars()
            .all()
            if wanted
            else []
        )
        notified = [u.id for u in users]
        # Filled before the insert, so mail is still tried if the rows fail.
        for address in [u.email for u in users if u.email] + list(extra_emails):
            addresses.setdefault(address.strip().lower(), None)
        rows = [
            Notification(
                organization_id=org_id,
                user_id=user.id,
                kind=kind,
                title=title,
                body=body,
                link=link,
                entity_type=entity_type or "",
                entity_id=entity_id,
            )
            for user in users
        ]
        try:
            async with db.begin_nested():
                await NotificationRepository(db).add_many(rows)
        except Exception:  # noqa: BLE001 - the savepoint is undone; the caller's work is intact
            log.exception("staff_notification_rows_failed", kind=kind)
        await db.commit()  # nothing left pending; ends the open transaction before mail
    except Exception:  # noqa: BLE001 - a notification problem must never break the action
        log.exception("staff_notification_failed", kind=kind)
    # The phone's notification shade is public: no patient name or treatment goes in a push.
    await push_to_users(
        db,
        notified,
        title=push_title or title.split(":")[0],
        body=push_body,
        link=link,
        kind=kind,
    )
    if email:
        await _send_emails(org_id, org_name, list(addresses), title, body, link, kind)


async def _send_emails(
    org_id: uuid.UUID,
    org_name: str,
    addresses: list[str],
    title: str,
    body: str,
    link: str,
    kind: str,
) -> None:
    """Best effort, from plain values only (no database). Bounded in time per mail and in total."""
    if not addresses:
        return
    try:
        sender = get_email_sender()
        text = (
            f"{body}\n\nOpen it here: {get_settings().web_base_url.rstrip('/')}{link}\n\n{org_name}"
        )
        started = time.monotonic()
        for position, address in enumerate(addresses):
            if time.monotonic() - started > EMAIL_BUDGET_SECONDS:
                log.warning(
                    "staff_notification_emails_skipped",
                    kind=kind,
                    skipped=len(addresses) - position,
                )
                return
            try:
                await asyncio.wait_for(
                    sender.send(
                        EmailMessage(
                            organization_id=org_id,
                            to=address,
                            subject=f"{title} - {org_name}",
                            body=text,
                        )
                    ),
                    timeout=EMAIL_TIMEOUT_SECONDS,
                )
            except Exception:  # noqa: BLE001 - includes the timeout
                log.exception("staff_notification_email_failed", kind=kind)
    except Exception:  # noqa: BLE001
        log.exception("staff_notification_email_failed", kind=kind)


async def appointment_recipients(
    db: AsyncSession, appointment: Appointment
) -> tuple[set[uuid.UUID], list[str]]:
    """Who hears about an appointment: its doctor always, plus managers who can see it.

    Returns the user ids and the extra email addresses (the doctor's own address, only when the
    doctor has no linked login).
    """
    org_id = appointment.organization_id
    ids: set[uuid.UUID] = set()
    extra: list[str] = []
    doctor_login = (
        (
            await db.execute(
                select(Membership.user_id).where(
                    Membership.organization_id == org_id,
                    Membership.staff_id == appointment.staff_id,
                )
            )
        )
        .scalars()
        .first()
    )
    if doctor_login is not None:
        ids.add(doctor_login)
    else:
        staff = await db.get(Staff, appointment.staff_id)
        if staff is not None and staff.email:
            extra.append(staff.email)
    members = (
        (
            await db.execute(
                select(Membership).where(
                    Membership.organization_id == org_id, Membership.role.in_(_ADMIN_ROLES)
                )
            )
        )
        .scalars()
        .all()
    )
    for member in members:
        scope = await build_scope(db, org_id, member, member.role)
        if scope.allows_appointment(appointment.staff_id, appointment.location_id):
            ids.add(member.user_id)
    return ids, extra


_EVENTS = {
    NotificationKind.APPOINTMENT_BOOKED: ("New appointment", "booked"),
    NotificationKind.APPOINTMENT_RESCHEDULED: ("Appointment rescheduled", "rescheduled"),
    NotificationKind.APPOINTMENT_CANCELLED: ("Appointment cancelled", "cancelled"),
}


async def notify_appointment_event(
    db: AsyncSession,
    appointment: Appointment,
    kind: NotificationKind,
    actor_user_id: uuid.UUID | None,
) -> None:
    """One staff notification for a booked, rescheduled or cancelled appointment."""
    try:
        org = await db.get(Organization, appointment.organization_id)
        customer = await db.get(Customer, appointment.customer_id)
        service = await db.get(Service, appointment.service_id)
        staff = await db.get(Staff, appointment.staff_id)
        branch = await db.get(Location, appointment.location_id)
        if org is None or customer is None or service is None or staff is None:
            return
        user_ids, extra = await appointment_recipients(db, appointment)
        headline, verb = _EVENTS[kind]
        customer_name, service_name = clean(customer.name), clean(service.name)
        staff_name = clean(staff.name)
        when = _clock(appointment.start_at.astimezone(ZoneInfo(org.timezone)))
        where = f" at {clean(branch.name)}" if branch else ""
        await notify_users(
            db,
            org.id,
            user_ids,
            kind=kind,
            title=f"{headline}: {customer_name}",
            body=f"{customer_name} - {service_name} with {staff_name}, {when}{where} ({verb}).",
            link=CALENDAR_LINK,
            entity_type="appointment",
            entity_id=appointment.id,
            actor_user_id=actor_user_id,
            extra_emails=extra,
        )
    except Exception:  # noqa: BLE001 - never fail a booking over a notification
        log.exception("appointment_staff_notification_failed", appointment_id=str(appointment.id))
