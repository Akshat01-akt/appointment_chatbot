"""Emails and texts about appointments. Best effort: a problem must never undo a booking."""

from typing import Literal

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.permissions import Role
from app.integrations.messaging.email import EmailMessage, get_email_sender
from app.integrations.messaging.sms import (
    SmsMessage,
    get_sms_sender,
    normalize_phone,
    reserve_sms,
)
from app.models.booking import Appointment, Customer
from app.models.conversation import Conversation, Message, MessageRole
from app.models.location import Location
from app.models.notification import NotificationKind
from app.models.organization import Membership, Organization
from app.models.scheduling import Service, Staff
from app.models.user import User
from app.services.email_templates import build_message
from app.services.push import push_to_patient

log = structlog.get_logger()

Kind = Literal["booked", "rescheduled", "cancelled"]

_HEADLINE = {
    "booked": ("Your appointment is confirmed", "Your appointment is confirmed."),
    "rescheduled": ("Your appointment was rescheduled", "Your appointment was moved."),
    "cancelled": ("Your appointment was cancelled", "Your appointment was cancelled."),
}


def _clock(moment: object) -> str:
    local = moment  # a timezone-aware datetime in the clinic's timezone
    return f"{local:%A %d %B %Y} at {local.hour % 12 or 12}:{local:%M} {local:%p}"  # type: ignore[attr-defined]


def _reference(appointment_id: object) -> str:
    """A short, readable reference for the patient (the first 8 characters of the id)."""
    short = str(appointment_id).replace("-", "")[:8].upper()
    return f"{short[:4]}-{short[4:]}"


async def _confirmation(
    db: AsyncSession,
    org: Organization,
    appointment: Appointment,
    customer: Customer,
    service: Service,
    staff: Staff,
    branch: Location | None,
    manage: str,
) -> EmailMessage:
    """The booking confirmation, in the clinic's own template (or the platform default)."""
    from zoneinfo import ZoneInfo

    local = appointment.start_at.astimezone(ZoneInfo(org.timezone))
    return await build_message(
        db,
        org,
        "appointment_confirmation",
        str(customer.email),
        {
            "patient_name": customer.name,
            "appointment_id": _reference(appointment.id),
            "service_name": service.name,
            "specialist_name": staff.name,
            "appointment_date": f"{local:%A}, {local.day} {local:%B %Y}",
            "appointment_time": f"{local.hour % 12 or 12}:{local:%M} {local:%p}",
            "appointment_type": "In-person",
            "clinic_address": (branch.address or "") if branch else "",
            "manage_link": manage,
        },
    )


async def notify_appointment(db: AsyncSession, appointment: Appointment, kind: Kind) -> None:
    await _notify_email(db, appointment, kind)
    await _notify_sms(db, appointment, kind)
    await _notify_push(db, appointment, kind)


_SMS_LEAD = {
    "booked": "appointment confirmed for",
    "rescheduled": "appointment moved to",
    "cancelled": "appointment cancelled (it was",
}


async def _notify_sms(db: AsyncSession, appointment: Appointment, kind: Kind) -> None:
    """A short text to the number the patient gave, if they agreed to be contacted.

    It names the clinic, time and reference, but not the doctor or treatment: the text passes
    through a phone's message app and the SMS gateway.
    """
    try:
        sender = get_sms_sender()
        customer = await db.get(Customer, appointment.customer_id)
        if sender is None or customer is None or customer.consent_given_at is None:
            return
        number = normalize_phone(customer.phone)
        org = await db.get(Organization, appointment.organization_id)
        if number is None or org is None:
            return
        from zoneinfo import ZoneInfo

        local = appointment.start_at.astimezone(ZoneInfo(org.timezone))
        when = f"{local:%a} {local.day} {local:%b}, {local.hour % 12 or 12}:{local:%M} {local:%p}"
        ending = ")" if kind == "cancelled" else ""
        manage = f"{get_settings().web_base_url.rstrip('/')}/book/{org.slug}/appointments"
        body = (
            f"{org.name}: {_SMS_LEAD[kind]} {when}{ending}. "
            f"Ref {_reference(appointment.id)}. Manage: {manage}"
        )
        if not await reserve_sms():
            log.warning("sms_allowance_used_up", appointment_id=str(appointment.id))
            return
        await sender.send(SmsMessage(to=number, body=body))
    except Exception:  # noqa: BLE001 - never fail the booking over a text
        log.exception("appointment_sms_failed", appointment_id=str(appointment.id))


async def _notify_push(db: AsyncSession, appointment: Appointment, kind: Kind) -> None:
    """A push to the patient's signed-in phones and browsers. Like the text, it names the clinic and
    time but not the doctor or treatment."""
    try:
        customer = await db.get(Customer, appointment.customer_id)
        org = await db.get(Organization, appointment.organization_id)
        if customer is None or not customer.email or org is None:
            return
        from zoneinfo import ZoneInfo

        local = appointment.start_at.astimezone(ZoneInfo(org.timezone))
        when = f"{local:%a} {local.day} {local:%b}, {local.hour % 12 or 12}:{local:%M} {local:%p}"
        await push_to_patient(
            db,
            org.id,
            customer.email,
            title=_HEADLINE[kind][0],
            body=f"{org.name}: {when}",
            link=f"/book/{org.slug}/appointments",
            kind=f"appointment.{kind}",
        )
    except Exception:  # noqa: BLE001 - never fail the booking over a push
        log.exception("appointment_push_failed", appointment_id=str(appointment.id))


async def _notify_email(db: AsyncSession, appointment: Appointment, kind: Kind) -> None:
    try:
        customer = await db.get(Customer, appointment.customer_id)
        # Only people who agreed to be contacted, and only if we have an address.
        if customer is None or not customer.email or customer.consent_given_at is None:
            return
        org = await db.get(Organization, appointment.organization_id)
        service = await db.get(Service, appointment.service_id)
        staff = await db.get(Staff, appointment.staff_id)
        branch = await db.get(Location, appointment.location_id)
        if org is None or service is None or staff is None:
            return
        from zoneinfo import ZoneInfo

        when = _clock(appointment.start_at.astimezone(ZoneInfo(org.timezone)))
        subject, lead = _HEADLINE[kind]
        manage = f"{get_settings().web_base_url.rstrip('/')}/book/{org.slug}/appointments"
        where = (
            f"\nWhere: {branch.name}" + (f", {branch.address}" if branch.address else "")
            if branch
            else ""
        )
        if kind == "booked":
            message = await _confirmation(
                db, org, appointment, customer, service, staff, branch, manage
            )
        else:
            message = EmailMessage(
                organization_id=org.id,
                to=customer.email,
                subject=f"{subject} - {org.name}",
                body=(
                    f"Hi {customer.name},\n\n{lead}\n\n"
                    f"{service.name} with {staff.name}\nWhen: {when}{where}\n\n"
                    f"See, move or cancel it here: {manage}\n\n{org.name}"
                ),
            )
        await get_email_sender().send(message)
    except Exception:  # noqa: BLE001 - never fail the booking over an email
        log.exception("appointment_email_failed", appointment_id=str(appointment.id))


async def notify_staff_handoff(
    db: AsyncSession,
    organization: Organization,
    conversation: Conversation,
    kind: NotificationKind = NotificationKind.HANDOFF_REQUESTED,
) -> None:
    """Tell the clinic team a patient wants a person. Once per conversation, best effort."""
    if conversation.state.get("alerted"):
        return
    try:
        recipients = (
            (
                await db.execute(
                    select(User.email)
                    .join(Membership, Membership.user_id == User.id)
                    .where(
                        Membership.organization_id == organization.id,
                        Membership.role.in_([Role.OWNER, Role.CLINIC_ADMIN, Role.RECEPTIONIST]),
                    )
                    .distinct()
                )
            )
            .scalars()
            .all()
        )
        first = (
            await db.execute(
                select(Message.content)
                .where(
                    Message.organization_id == organization.id,
                    Message.conversation_id == conversation.id,
                    Message.role == MessageRole.CUSTOMER,
                )
                .order_by(Message.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        who = conversation.customer_name or "A visitor"
        inbox = f"{get_settings().web_base_url.rstrip('/')}/dashboard/conversations"
        sender = get_email_sender()
        for address in recipients:
            try:
                await sender.send(
                    EmailMessage(
                        organization_id=organization.id,
                        to=address,
                        subject=f"A patient wants to talk to you - {organization.name}",
                        body=(
                            f"{who} asked to speak with a person.\n\n"
                            f"Reason: {conversation.handoff_reason or 'not given'}\n"
                            f"Their message: {(first or '')[:500]}\n\n"
                            f"Reply in the inbox: {inbox}"
                        ),
                    )
                )
            except Exception:  # noqa: BLE001 - a mail problem must not stop the bell and the push
                log.exception("handoff_email_failed", conversation_id=str(conversation.id))
        conversation.state = {**conversation.state, "alerted": True}
        await db.commit()
        # The bell and a push (the email above already went out). Imported here: that module
        # imports this one.
        from app.services.staff_notifications import notify_users

        team = (
            (
                await db.execute(
                    select(Membership.user_id).where(
                        Membership.organization_id == organization.id,
                        Membership.role.in_([Role.OWNER, Role.CLINIC_ADMIN, Role.RECEPTIONIST]),
                    )
                )
            )
            .scalars()
            .all()
        )
        callback = kind == NotificationKind.CALLBACK_REQUESTED
        await notify_users(
            db,
            organization.id,
            team,
            kind=kind,
            title="Call-back requested" if callback else "A patient wants to talk to you",
            body=f"{who} asked for a call back."
            if callback
            else f"{who} asked to speak with a person.",
            link="/dashboard/conversations",
            entity_type="conversation",
            entity_id=conversation.id,
            email=False,
            push_body="Open the inbox to reply.",
        )
    except Exception:  # noqa: BLE001 - an alert problem must not break the chat
        log.exception("handoff_alert_failed", conversation_id=str(conversation.id))
