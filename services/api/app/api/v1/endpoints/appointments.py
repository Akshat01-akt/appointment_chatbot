import uuid
from datetime import date, datetime

from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import TenantContext, require_permission
from app.models.booking import AppointmentStatus
from app.repositories.appointments import AppointmentRepository, CustomerRepository
from app.repositories.scheduling import ServiceRepository
from app.schemas.appointment import (
    AppointmentCancel,
    AppointmentCreate,
    AppointmentOut,
    AppointmentReschedule,
    CustomerOut,
)
from app.schemas.scheduling import SlotOut
from app.services.appointments import Actor, AppointmentService
from app.services.scheduling import AvailabilityService

router = APIRouter(tags=["appointments"])

IdempotencyKey = Header(default=None, min_length=8, max_length=100)


def _booking(ctx: TenantContext, db: AsyncSession) -> AppointmentService:
    return AppointmentService(db, ctx.org_id, ctx.organization.timezone)


@router.get("/availability")
async def get_availability(
    service_id: uuid.UUID,
    day: date = Query(alias="date", description="Local date in the organization's timezone"),
    staff_id: uuid.UUID | None = None,
    ctx: TenantContext = Depends(require_permission(Permission.APPOINTMENTS_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[SlotOut]:
    service = await ServiceRepository(db).get(ctx.org_id, service_id)
    if service is None:
        raise AppError(404, "not_found", "Service not found.")
    availability = AvailabilityService(db, ctx.org_id, ctx.organization.timezone)
    slots = await availability.slots(service, day, staff_id=staff_id, enforce_lead_time=False)
    return [
        SlotOut(staff_id=s.staff_id, location_id=s.location_id, start_at=s.start, end_at=s.end)
        for s in slots
    ]


@router.post("/appointments", status_code=status.HTTP_201_CREATED)
async def create_appointment(
    data: AppointmentCreate,
    response: Response,
    idempotency_key: str | None = IdempotencyKey,
    ctx: TenantContext = Depends(require_permission(Permission.APPOINTMENTS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> AppointmentOut:
    service = _booking(ctx, db)
    appointment = await service.create(
        data, actor=Actor.STAFF, user=ctx.user, idempotency_key=idempotency_key
    )
    return (await service.present([appointment]))[0]


@router.get("/appointments")
async def list_appointments(
    start: datetime | None = Query(default=None, alias="from"),
    end: datetime | None = Query(default=None, alias="to"),
    staff_id: uuid.UUID | None = None,
    status_filter: AppointmentStatus | None = Query(default=None, alias="status"),
    ctx: TenantContext = Depends(require_permission(Permission.APPOINTMENTS_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[AppointmentOut]:
    rows = await AppointmentRepository(db).search(ctx.org_id, start, end, staff_id, status_filter)
    return await _booking(ctx, db).present(rows)


@router.get("/appointments/{appointment_id}")
async def get_appointment(
    appointment_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.APPOINTMENTS_READ)),
    db: AsyncSession = Depends(get_session),
) -> AppointmentOut:
    appointment = await AppointmentRepository(db).get(ctx.org_id, appointment_id)
    if appointment is None:
        raise AppError(404, "not_found", "Appointment not found.")
    return (await _booking(ctx, db).present([appointment]))[0]


@router.post("/appointments/{appointment_id}/reschedule")
async def reschedule_appointment(
    appointment_id: uuid.UUID,
    data: AppointmentReschedule,
    ctx: TenantContext = Depends(require_permission(Permission.APPOINTMENTS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> AppointmentOut:
    service = _booking(ctx, db)
    appointment = await service.reschedule(appointment_id, data, actor=Actor.STAFF, user=ctx.user)
    return (await service.present([appointment]))[0]


@router.post("/appointments/{appointment_id}/cancel")
async def cancel_appointment(
    appointment_id: uuid.UUID,
    data: AppointmentCancel,
    ctx: TenantContext = Depends(require_permission(Permission.APPOINTMENTS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> AppointmentOut:
    service = _booking(ctx, db)
    appointment = await service.cancel(
        appointment_id, data.reason, actor=Actor.STAFF, user=ctx.user
    )
    return (await service.present([appointment]))[0]


@router.get("/customers")
async def list_customers(
    ctx: TenantContext = Depends(require_permission(Permission.CUSTOMERS_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[CustomerOut]:
    rows = await CustomerRepository(db).list(ctx.org_id)
    return [CustomerOut(id=c.id, name=c.name, email=c.email, phone=c.phone) for c in rows]
