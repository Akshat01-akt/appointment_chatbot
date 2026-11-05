"""Public, read-only pages of the patient portal: catalog, free slots, FAQs and contact details.

Everything is scoped by the clinic slug and exists only for a published receptionist."""

import re
import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.public import _live_receptionist
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.db.session import get_session
from app.integrations.messaging.email import get_email_sender
from app.models.conversation import (
    Conversation,
    ConversationChannel,
    ConversationStatus,
    Message,
    MessageRole,
)
from app.models.knowledge import DocumentKind, DocumentStatus
from app.models.notification import NotificationKind
from app.repositories.appointments import AppointmentRepository, CustomerRepository
from app.repositories.conversations import ConversationRepository
from app.repositories.knowledge import KnowledgeRepository
from app.repositories.locations import LocationRepository
from app.repositories.scheduling import AvailabilityRepository, ServiceRepository, StaffRepository
from app.schemas.portal import (
    BranchOut,
    CallbackOut,
    CallbackRequest,
    CatalogOut,
    ClinicOut,
    ContactOut,
    DayHours,
    FaqOut,
    PortalDoctor,
    PortalService,
    PortalSlot,
    Span,
    hhmm,
)
from app.services.notifications import notify_staff_handoff
from app.services.patient_auth import PatientAuthService, patient_cookie_name
from app.services.scheduling import AvailabilityService

router = APIRouter(prefix="/public/{slug}", tags=["portal"])

portal_limit = Depends(rate_limit("portal", per_minute=lambda: 120))
callback_limit = Depends(
    rate_limit("callback", per_minute=lambda: get_settings().callback_per_minute)
)


@router.get("/catalog")
async def catalog(slug: str, db: AsyncSession = Depends(get_session)) -> CatalogOut:
    org, _ = await _live_receptionist(slug, db)
    services = [s for s in await ServiceRepository(db).list_all(org.id) if s.is_active]
    staff = [m for m in await StaffRepository(db).list_all(org.id) if m.is_active]
    ids = [m.id for m in staff]
    offered = await StaffRepository(db).service_ids(org.id, ids)
    specialties = await StaffRepository(db).specialty_names(
        [m.specialty_id for m in staff if m.specialty_id is not None]
    )
    qualifications = await StaffRepository(db).qualification_names(org.id, ids)
    rules = await AvailabilityRepository(db).rules(org.id, ids, active_branches_only=True)
    days: dict[uuid.UUID, set[int]] = {}
    for rule in rules:
        days.setdefault(rule.staff_id, set()).add(rule.weekday)
    active = {s.id for s in services}
    return CatalogOut(
        clinic=ClinicOut(name=org.name, timezone=org.timezone),
        services=[
            PortalService(
                id=s.id,
                name=s.name,
                description=s.description,
                duration_minutes=s.duration_minutes,
                price_minor=s.price_minor,
                currency=s.currency,
            )
            for s in services
        ],
        doctors=[
            PortalDoctor(
                id=m.id,
                name=m.name,
                title=m.title,
                specialty=specialties.get(m.specialty_id) if m.specialty_id else None,
                qualifications=qualifications.get(m.id, []),
                service_ids=sorted(i for i in offered.get(m.id, []) if i in active),
                working_weekdays=sorted(days.get(m.id, set())),
            )
            for m in staff
        ],
    )


@router.get("/availability", dependencies=[portal_limit])
async def availability(
    slug: str,
    service_id: uuid.UUID,
    request: Request,
    day: date = Query(alias="date", description="Local date at the clinic"),
    staff_id: uuid.UUID | None = None,
    exclude_appointment_id: uuid.UUID | None = Query(
        default=None, description="A visit the signed-in patient is moving: it does not block times"
    ),
    db: AsyncSession = Depends(get_session),
) -> list[PortalSlot]:
    org, _ = await _live_receptionist(slug, db)
    service = await ServiceRepository(db).get(org.id, service_id)
    if service is None or not service.is_active:
        raise AppError(404, "not_found", "Service not found.")
    ignore = None
    if exclude_appointment_id is not None:
        # Only honoured for the patient who owns that visit; for anyone else it changes nothing.
        email = await PatientAuthService(db, org, get_settings(), get_email_sender()).session_email(
            request.cookies.get(patient_cookie_name(slug))
        )
        customer = await CustomerRepository(db).get_by_email(org.id, email) if email else None
        visit = await AppointmentRepository(db).get(org.id, exclude_appointment_id)
        if customer and visit and visit.customer_id == customer.id:
            ignore = visit.id
    slots = await AvailabilityService(db, org.id, org.timezone).slots(
        service, day, staff_id=staff_id, enforce_lead_time=True, exclude_appointment_id=ignore
    )
    return [PortalSlot(staff_id=s.staff_id, start_at=s.start) for s in slots]


@router.get("/faqs")
async def faqs(slug: str, db: AsyncSession = Depends(get_session)) -> list[FaqOut]:
    org, _ = await _live_receptionist(slug, db)
    out: list[FaqOut] = []
    for doc in await KnowledgeRepository(db).documents(org.id):
        if doc.kind != DocumentKind.FAQ or doc.status != DocumentStatus.READY:
            continue
        match = re.match(r"Q:.*?\nA:\s*(.*)\Z", doc.content, re.DOTALL)
        out.append(FaqOut(question=doc.title, answer=match.group(1) if match else doc.content))
    return out


@router.get("/contact")
async def contact(slug: str, db: AsyncSession = Depends(get_session)) -> ContactOut:
    org, _ = await _live_receptionist(slug, db)
    branches = list(await LocationRepository(db).list_active(org.id))
    staff = [m for m in await StaffRepository(db).list_all(org.id) if m.is_active]
    rules = await AvailabilityRepository(db).rules(
        org.id, [m.id for m in staff], active_branches_only=True
    )
    by_day: dict[int, list[list[str]]] = {d: [] for d in range(7)}
    for rule in sorted(rules, key=lambda r: (r.weekday, r.start_time)):
        spans = by_day[rule.weekday]
        start, end = hhmm(rule.start_time), hhmm(rule.end_time)
        if spans and start <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], end)
        else:
            spans.append([start, end])
    first = branches[0] if branches else None
    return ContactOut(
        name=org.name,
        phone=next((b.phone for b in branches if b.phone), None),
        email=next((b.email for b in branches if b.email), None),
        address=first.address if first else None,
        hours=[
            DayHours(weekday=d, spans=[Span(start=s, end=e) for s, e in by_day[d]])
            for d in range(7)
        ],
        locations=[
            BranchOut(name=b.name, address=b.address, phone=b.phone, email=b.email)
            for b in branches
        ],
    )


@router.post(
    "/callback-request",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[callback_limit],
)
async def callback_request(
    slug: str, data: CallbackRequest, db: AsyncSession = Depends(get_session)
) -> CallbackOut:
    """A patient asks for a call back. It lands in the staff inbox as a conversation that needs a
    person, and the team is alerted."""
    org, _ = await _live_receptionist(slug, db)
    conversations = ConversationRepository(db)
    conversation = await conversations.add(
        Conversation(
            organization_id=org.id,
            channel=ConversationChannel.WEB,
            status=ConversationStatus.HUMAN,
            customer_name=data.name,
            customer_email=data.email.lower() if data.email else None,
            handoff_reason="Call-back request",
        )
    )
    lines = [f"Call-back request from {data.name}", f"Phone: {data.phone}"]
    if data.email:
        lines.append(f"Email: {data.email}")
    if data.preferred_time:
        lines.append(f"Best time to call: {data.preferred_time}")
    if data.message:
        lines.append(f"Message: {data.message}")
    await conversations.add_message(
        Message(
            organization_id=org.id,
            conversation_id=conversation.id,
            role=MessageRole.CUSTOMER,
            content="\n".join(lines),
        ),
        conversation,
    )
    await db.commit()
    await notify_staff_handoff(db, org, conversation, NotificationKind.CALLBACK_REQUESTED)
    return CallbackOut(reference=str(conversation.id)[:8])
