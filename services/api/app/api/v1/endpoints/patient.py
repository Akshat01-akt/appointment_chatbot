import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints.public import _live_receptionist
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.db.session import get_session
from app.integrations.messaging.email import EmailSender, get_email_sender
from app.models.booking import Appointment, AppointmentStatus
from app.models.organization import Organization
from app.repositories.appointments import AppointmentRepository, CustomerRepository
from app.repositories.device_tokens import DeviceTokenRepository
from app.repositories.scheduling import ServiceRepository, StaffRepository
from app.schemas.appointment import AppointmentCreate, AppointmentReschedule, CustomerInput
from app.schemas.device import DeviceIn, DeviceOut
from app.schemas.patient import (
    CodeRequest,
    CodeVerify,
    GuestBooking,
    PatientAppointmentOut,
    PatientBooking,
    PatientCancel,
    PatientOut,
    PatientReschedule,
)
from app.services.appointments import Actor, AppointmentService
from app.services.patient_auth import PatientAuthService
from app.services.patient_auth import patient_cookie_name as cookie_name

router = APIRouter(prefix="/public/{slug}/patient", tags=["patient"])

otp_limit = Depends(rate_limit("patient_otp"))
verify_limit = Depends(rate_limit("patient_verify"))
booking_limit = Depends(
    rate_limit("patient_booking", per_minute=lambda: get_settings().patient_booking_per_minute)
)
guest_limit = Depends(
    rate_limit("guest_booking", per_minute=lambda: get_settings().guest_booking_per_minute)
)


@dataclass
class PatientContext:
    org: Organization
    email: str
    token: str


async def _auth(
    slug: str,
    db: AsyncSession = Depends(get_session),
    settings: Settings = Depends(get_settings),
    sender: EmailSender = Depends(get_email_sender),
) -> PatientAuthService:
    org, _ = await _live_receptionist(slug, db)
    return PatientAuthService(db, org, settings, sender)


async def optional_patient(
    slug: str, request: Request, service: PatientAuthService = Depends(_auth)
) -> PatientContext | None:
    token = request.cookies.get(cookie_name(slug))
    email = await service.session_email(token)
    return PatientContext(service.org, email, token or "") if email else None


async def current_patient(
    patient: PatientContext | None = Depends(optional_patient),
) -> PatientContext:
    if patient is None:
        raise AppError(401, "not_signed_in", "Sign in with your email to continue.")
    return patient


@router.post("/otp", status_code=status.HTTP_204_NO_CONTENT, dependencies=[otp_limit])
async def request_code(data: CodeRequest, service: PatientAuthService = Depends(_auth)) -> None:
    await service.request_code(data.email)


@router.post("/verify", dependencies=[verify_limit])
async def verify_code(
    slug: str,
    data: CodeVerify,
    response: Response,
    service: PatientAuthService = Depends(_auth),
    settings: Settings = Depends(get_settings),
) -> PatientOut:
    token = await service.verify(data.email, data.code)
    response.set_cookie(
        cookie_name(slug),
        token,
        max_age=settings.patient_session_days * 86400,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path=f"/api/v1/public/{slug}",
    )
    return PatientOut(email=data.email, name=await service.display_name(data.email))


@router.get("/me")
async def me(
    patient: PatientContext = Depends(current_patient),
    service: PatientAuthService = Depends(_auth),
) -> PatientOut:
    return PatientOut(email=patient.email, name=await service.display_name(patient.email))


@router.put("/device")
async def register_device(
    data: DeviceIn,
    patient: PatientContext = Depends(current_patient),
    db: AsyncSession = Depends(get_session),
) -> DeviceOut:
    """Remember this phone or browser so booking changes reach the patient as push messages."""
    await DeviceTokenRepository(db).save(
        data.token,
        data.platform,
        organization_id=patient.org.id,
        patient_email=patient.email.lower(),
    )
    await db.commit()
    return DeviceOut()


@router.post("/device/remove", status_code=status.HTTP_204_NO_CONTENT)
async def remove_device(
    data: DeviceIn,
    patient: PatientContext = Depends(current_patient),
    db: AsyncSession = Depends(get_session),
) -> Response:
    await DeviceTokenRepository(db).remove(
        data.token, organization_id=patient.org.id, patient_email=patient.email.lower()
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    slug: str,
    request: Request,
    response: Response,
    service: PatientAuthService = Depends(_auth),
) -> None:
    await service.end_session(request.cookies.get(cookie_name(slug)))
    response.delete_cookie(cookie_name(slug), path=f"/api/v1/public/{slug}")


# ---------------------------------------------------------------------- the patient's own visits
async def _present(
    db: AsyncSession, org: Organization, appointments: list[Appointment]
) -> list[PatientAppointmentOut]:
    services = {x.id: x for x in await ServiceRepository(db).list_all(org.id)}
    staff = {x.id: x for x in await StaffRepository(db).list_all(org.id)}
    now = datetime.now(UTC)
    out: list[PatientAppointmentOut] = []
    for a in appointments:
        service = services[a.service_id]
        notice = timedelta(hours=service.cancellation_window_hours)
        out.append(
            PatientAppointmentOut(
                id=a.id,
                status=a.status.value,
                service_id=a.service_id,
                staff_id=a.staff_id,
                service_name=service.name,
                doctor_name=staff[a.staff_id].name,
                start_at=a.start_at,
                end_at=a.end_at,
                can_change=a.status == AppointmentStatus.CONFIRMED and now < a.start_at - notice,
            )
        )
    return out


async def _own(db: AsyncSession, patient: PatientContext, appointment_id: uuid.UUID) -> Appointment:
    """The patient's appointment, or the same 404 as for one that does not exist."""
    customer = await CustomerRepository(db).get_by_email(patient.org.id, patient.email)
    appointment = await AppointmentRepository(db).get(patient.org.id, appointment_id)
    if customer is None or appointment is None or appointment.customer_id != customer.id:
        raise AppError(404, "not_found", "Appointment not found.")
    return appointment


@router.get("/appointments")
async def my_appointments(
    patient: PatientContext = Depends(current_patient), db: AsyncSession = Depends(get_session)
) -> list[PatientAppointmentOut]:
    customer = await CustomerRepository(db).get_by_email(patient.org.id, patient.email)
    if customer is None:
        return []
    rows = await AppointmentRepository(db).for_customer(patient.org.id, customer.id)
    return await _present(db, patient.org, rows)


@router.post("/appointments", status_code=status.HTTP_201_CREATED, dependencies=[booking_limit])
async def book(
    data: PatientBooking,
    patient: PatientContext = Depends(current_patient),
    db: AsyncSession = Depends(get_session),
) -> PatientAppointmentOut:
    booking = AppointmentService(db, patient.org.id, patient.org.timezone)
    appointment = await booking.create(
        AppointmentCreate(
            service_id=data.service_id,
            staff_id=data.staff_id,
            start_at=data.start_at,
            customer=CustomerInput(
                name=data.name, email=patient.email, phone=data.phone, consent=data.consent
            ),
            notes=data.notes,
        ),
        actor=Actor.CUSTOMER,
    )
    return (await _present(db, patient.org, [appointment]))[0]


@router.post("/appointments/guest", status_code=status.HTTP_201_CREATED, dependencies=[guest_limit])
async def book_as_guest(
    slug: str, data: GuestBooking, db: AsyncSession = Depends(get_session)
) -> PatientAppointmentOut:
    """Book without a sign-in code. Seeing or changing visits later still needs the code."""
    org, _ = await _live_receptionist(slug, db)
    booking = AppointmentService(db, org.id, org.timezone)
    appointment = await booking.create(
        AppointmentCreate(
            service_id=data.service_id,
            staff_id=data.staff_id,
            start_at=data.start_at,
            customer=CustomerInput(
                name=data.name, email=data.email, phone=data.phone, consent=data.consent
            ),
            notes=data.notes,
        ),
        actor=Actor.CUSTOMER,
    )
    return (await _present(db, org, [appointment]))[0]


@router.post("/appointments/{appointment_id}/cancel", dependencies=[booking_limit])
async def cancel(
    appointment_id: uuid.UUID,
    data: PatientCancel,
    patient: PatientContext = Depends(current_patient),
    db: AsyncSession = Depends(get_session),
) -> PatientAppointmentOut:
    await _own(db, patient, appointment_id)
    booking = AppointmentService(db, patient.org.id, patient.org.timezone)
    appointment = await booking.cancel(appointment_id, data.reason, actor=Actor.CUSTOMER)
    return (await _present(db, patient.org, [appointment]))[0]


@router.post("/appointments/{appointment_id}/reschedule", dependencies=[booking_limit])
async def reschedule(
    appointment_id: uuid.UUID,
    data: PatientReschedule,
    patient: PatientContext = Depends(current_patient),
    db: AsyncSession = Depends(get_session),
) -> PatientAppointmentOut:
    await _own(db, patient, appointment_id)
    booking = AppointmentService(db, patient.org.id, patient.org.timezone)
    appointment = await booking.reschedule(
        appointment_id,
        AppointmentReschedule(start_at=data.start_at, staff_id=data.staff_id),
        actor=Actor.CUSTOMER,
    )
    return (await _present(db, patient.org, [appointment]))[0]
