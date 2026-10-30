"""Emails about appointments. Best effort: a mail problem must never undo a booking."""

from typing import Literal

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.permissions import Role
from app.integrations.messaging.email import EmailMessage, get_email_sender
from app.models.booking import Appointment, Customer
from app.models.conversation import Conversation, Message, MessageRole
from app.models.location import Location
from app.models.organization import Membership, Organization
from app.models.scheduling import Service, Staff
from app.models.user import User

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


async def notify_appointment(db: AsyncSession, appointment: Appointment, kind: Kind) -> None:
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
        await get_email_sender().send(
            EmailMessage(
                organization_id=org.id,
                to=customer.email,
                subject=f"{subject} - {org.name}",
                body=(
                    f"Hi {customer.name},\n\n{lead}\n\n"
                    f"{service.name} with {staff.name}\nWhen: {when}{where}\n\n"
                    f"See, move or cancel it here: {manage}\n\n{org.name}"
                ),
            )
        )
    except Exception:  # noqa: BLE001 - never fail the booking over an email
        log.exception("appointment_email_failed", appointment_id=str(appointment.id))


async def notify_staff_handoff(
    db: AsyncSession, organization: Organization, conversation: Conversation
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
        conversation.state = {**conversation.state, "alerted": True}
        await db.commit()
    except Exception:  # noqa: BLE001 - an alert problem must not break the chat
        log.exception("handoff_alert_failed", conversation_id=str(conversation.id))
