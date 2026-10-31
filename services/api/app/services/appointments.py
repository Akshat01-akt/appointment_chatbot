import hashlib
import json
import uuid
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.models.booking import (
    Appointment,
    AppointmentStatus,
    AppointmentStatusHistory,
    Customer,
)
from app.models.notification import NotificationKind
from app.models.scheduling import Service
from app.models.user import User
from app.repositories.appointments import AppointmentRepository, CustomerRepository
from app.repositories.locations import LocationRepository
from app.repositories.scheduling import ServiceRepository, StaffRepository
from app.schemas.appointment import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentReschedule,
    CustomerInput,
)
from app.services.access import AccessScope
from app.services.availability import Slot, blocked_period
from app.services.notifications import notify_appointment
from app.services.scheduling import AvailabilityService, rules_for
from app.services.staff_notifications import notify_appointment_event

OVERLAP_CONSTRAINT = "ex_appointments_no_overlap"
IDEMPOTENCY_CONSTRAINT = "uq_appointments_organization_id"


class Actor(StrEnum):
    STAFF = "staff"  # dashboard user: may override customer-facing notice rules
    CUSTOMER = "customer"  # public widget / AI on behalf of a customer


def _slot_unavailable() -> AppError:
    return AppError(409, "slot_unavailable", "That time is no longer available. Pick another slot.")


def _within(candidates: list[Slot], scope: AccessScope | None) -> list[Slot]:
    """Only the slots a member with this access scope may book."""
    if scope is None:
        return candidates
    return [c for c in candidates if scope.allows_appointment(c.staff_id, c.location_id)]


def _violates(error: IntegrityError, constraint: str) -> bool:
    return constraint in str(error.orig)


async def advisory_lock(db: AsyncSession, org_id: uuid.UUID, kind: str, ident: str) -> None:
    """Transaction-scoped lock; released on commit or rollback."""
    digest = hashlib.sha256(f"{org_id}:{kind}:{ident}".encode()).digest()
    key = int.from_bytes(digest[:8], "big", signed=True)
    await db.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": key})


async def lock_staff(db: AsyncSession, org_id: uuid.UUID, staff_ids: list[uuid.UUID]) -> None:
    """Hold the booking lock of these people until commit: no booking for them commits meanwhile.

    Always taken in id order, so two lockers cannot deadlock.
    """
    for staff_id in sorted(set(staff_ids), key=str):
        await advisory_lock(db, org_id, "staff", str(staff_id))


class AppointmentService:
    def __init__(self, db: AsyncSession, org_id: uuid.UUID, timezone: str) -> None:
        self.db = db
        self.org_id = org_id
        self.appointments = AppointmentRepository(db)
        self.customers = CustomerRepository(db)
        self.services = ServiceRepository(db)
        self.staff = StaffRepository(db)
        self.locations = LocationRepository(db)
        self.availability = AvailabilityService(db, org_id, timezone)

    # ----------------------------------------------------------------- create
    async def create(
        self,
        data: AppointmentCreate,
        *,
        actor: Actor,
        user: User | None = None,
        idempotency_key: str | None = None,
        conversation_id: uuid.UUID | None = None,
        scope: AccessScope | None = None,
    ) -> Appointment:
        fingerprint = hashlib.sha256(
            json.dumps(data.model_dump(mode="json"), sort_keys=True).encode()
        ).hexdigest()
        if idempotency_key:
            # Serialise retries of one request, then look again: a twin may have just committed.
            await self._advisory_lock("idempotency", idempotency_key)
            replay = await self._replay(idempotency_key, fingerprint)
            if replay is not None:
                return replay

        service = await self._active_service(data.service_id)
        start = data.start_at.astimezone(UTC)
        enforce = actor == Actor.CUSTOMER
        if enforce and data.customer.email:
            email = data.customer.email.lower()
            # Serialise one patient's bookings so two tabs cannot both pass the check.
            await self._advisory_lock("patient_day", f"{email}:{self._local_day(start)}")
            await self.ensure_one_per_day(email, start)
        if data.staff_id is not None:
            await self._eligible_staff(service, data.staff_id)
        candidates = await self.availability.slots_at(
            service, start, staff_id=data.staff_id, enforce_lead_time=enforce
        )
        candidates = _within(candidates, scope)
        if not candidates:
            raise _slot_unavailable()
        candidates = _within(
            await self._lock_and_recheck(
                candidates, service, start, data.staff_id, enforce_lead_time=enforce
            ),
            scope,
        )
        if not candidates:
            raise _slot_unavailable()

        customer = await self._customer(data.customer)
        # A rolled-back savepoint expires loaded objects, so keep plain values for the retry loop.
        customer_id, service_id = customer.id, service.id
        rules = rules_for(service, enforce_lead_time=False)
        blocked = blocked_period(start, rules)
        for slot in candidates:
            appointment = Appointment(
                organization_id=self.org_id,
                customer_id=customer_id,
                staff_id=slot.staff_id,
                service_id=service_id,
                location_id=slot.location_id,
                start_at=start,
                end_at=start + rules.duration,
                blocked_start=blocked.start,
                blocked_end=blocked.end,
                status=AppointmentStatus.CONFIRMED,
                notes=data.notes,
                idempotency_key=idempotency_key,
                request_fingerprint=fingerprint if idempotency_key else None,
                created_by=user.id if user else None,
                conversation_id=conversation_id,
            )
            try:
                async with self.db.begin_nested():
                    await self.appointments.add(appointment)
            except IntegrityError as error:
                if _violates(error, OVERLAP_CONSTRAINT):
                    continue  # someone booked this staff member first; try the next one
                if idempotency_key and _violates(error, IDEMPOTENCY_CONSTRAINT):
                    replay = await self._replay(idempotency_key, fingerprint)
                    if replay is not None:
                        return replay
                raise
            await self._history(appointment, None, user, "booked")
            await self.db.commit()
            await notify_appointment(self.db, appointment, "booked")
            await notify_appointment_event(
                self.db, appointment, NotificationKind.APPOINTMENT_BOOKED, user.id if user else None
            )
            return appointment
        raise _slot_unavailable()

    # ------------------------------------------------------------- reschedule
    async def reschedule(
        self,
        appointment_id: uuid.UUID,
        data: AppointmentReschedule,
        *,
        actor: Actor,
        user: User | None = None,
        scope: AccessScope | None = None,
    ) -> Appointment:
        appointment = await self._confirmed(appointment_id, scope)
        service = await self._service(appointment.service_id)
        self._check_notice(appointment, service, actor, "reschedule")

        start = data.start_at.astimezone(UTC)
        if actor == Actor.CUSTOMER:
            owner = await self.db.get(Customer, appointment.customer_id)
            if owner is not None and owner.email:
                email = owner.email.lower()
                await self._advisory_lock("patient_day", f"{email}:{self._local_day(start)}")
                await self.ensure_one_per_day(email, start, ignore=appointment.id)
        if data.staff_id is not None:
            await self._eligible_staff(service, data.staff_id)
        candidates = await self.availability.slots_at(
            service,
            start,
            staff_id=data.staff_id,
            enforce_lead_time=actor == Actor.CUSTOMER,
            exclude_appointment_id=appointment.id,
        )
        candidates = _within(candidates, scope)
        if not candidates:
            raise _slot_unavailable()
        candidates = _within(
            await self._lock_and_recheck(
                candidates,
                service,
                start,
                data.staff_id,
                enforce_lead_time=actor == Actor.CUSTOMER,
                exclude_appointment_id=appointment.id,
            ),
            scope,
        )
        if not candidates:
            raise _slot_unavailable()
        if data.staff_id is None:
            # Keep the same person when possible.
            candidates.sort(key=lambda s: s.staff_id != appointment.staff_id)

        rules = rules_for(service, enforce_lead_time=False)
        blocked = blocked_period(start, rules)
        previous = appointment.start_at
        for slot in candidates:
            try:
                async with self.db.begin_nested():
                    appointment.staff_id = slot.staff_id
                    appointment.location_id = slot.location_id
                    appointment.start_at = start
                    appointment.end_at = start + rules.duration
                    appointment.blocked_start = blocked.start
                    appointment.blocked_end = blocked.end
                    await self.db.flush()
            except IntegrityError as error:
                if _violates(error, OVERLAP_CONSTRAINT):
                    await self.db.refresh(appointment)  # the failed attempt expired it
                    continue
                raise
            await self._history(
                appointment,
                AppointmentStatus.CONFIRMED,
                user,
                f"rescheduled from {previous.isoformat()}",
            )
            await self.db.commit()
            await notify_appointment(self.db, appointment, "rescheduled")
            await notify_appointment_event(
                self.db,
                appointment,
                NotificationKind.APPOINTMENT_RESCHEDULED,
                user.id if user else None,
            )
            return appointment
        await self.db.rollback()
        raise _slot_unavailable()

    def _local_day(self, moment: datetime) -> date:
        return self.availability.local_date(moment)

    async def ensure_one_per_day(
        self, email: str, start: datetime, *, ignore: uuid.UUID | None = None
    ) -> None:
        """A patient may hold one confirmed visit per clinic-local day. Staff are not limited."""
        customer = await self.customers.get_by_email(self.org_id, email.lower())
        if customer is None:
            return
        tz = self.availability.tz
        day = self._local_day(start)
        first = datetime.combine(day, time.min, tzinfo=tz).astimezone(UTC)
        last = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)
        query = select(Appointment.id).where(
            Appointment.organization_id == self.org_id,
            Appointment.customer_id == customer.id,
            Appointment.status == AppointmentStatus.CONFIRMED,
            Appointment.start_at >= first,
            Appointment.start_at < last,
        )
        if ignore is not None:
            query = query.where(Appointment.id != ignore)
        if (await self.db.execute(query.limit(1))).first() is not None:
            raise AppError(
                409,
                "one_per_day",
                "You already have an appointment that day. Pick another day or change that one.",
            )

    def ensure_customer_may_change(
        self, appointment: Appointment, service: Service, verb: str
    ) -> None:
        """Raise `policy_window` if a customer is too close to the start to change it."""
        self._check_notice(appointment, service, Actor.CUSTOMER, verb)

    # ----------------------------------------------------------------- cancel
    async def cancel(
        self,
        appointment_id: uuid.UUID,
        reason: str | None,
        *,
        actor: Actor,
        user: User | None = None,
        scope: AccessScope | None = None,
    ) -> Appointment:
        appointment = await self._confirmed(appointment_id, scope)
        service = await self._service(appointment.service_id)
        self._check_notice(appointment, service, actor, "cancel")
        appointment.status = AppointmentStatus.CANCELLED
        await self._history(appointment, AppointmentStatus.CONFIRMED, user, reason or "cancelled")
        await self.db.commit()
        await notify_appointment(self.db, appointment, "cancelled")
        await notify_appointment_event(
            self.db, appointment, NotificationKind.APPOINTMENT_CANCELLED, user.id if user else None
        )
        return appointment

    # ------------------------------------------------------------------ views
    async def present(self, appointments: list[Appointment]) -> list[AppointmentOut]:
        services = {s.id: s for s in await self.services.list_all(self.org_id)}
        staff = {s.id: s for s in await self.staff.list_all(self.org_id)}
        customers = {c.id: c for c in await self.customers.list(self.org_id)}
        locations = {x.id: x for x in await self.locations.list(self.org_id)}
        return [
            AppointmentOut(
                id=a.id,
                status=a.status,
                start_at=a.start_at,
                end_at=a.end_at,
                service_id=a.service_id,
                service_name=services[a.service_id].name,
                staff_id=a.staff_id,
                staff_name=staff[a.staff_id].name,
                location_id=a.location_id,
                location_name=locations[a.location_id].name,
                customer_id=a.customer_id,
                customer_name=customers[a.customer_id].name,
                customer_email=customers[a.customer_id].email,
                notes=a.notes,
            )
            for a in appointments
        ]

    # ---------------------------------------------------------------- helpers
    async def _replay(self, key: str, fingerprint: str) -> Appointment | None:
        existing = await self.appointments.get_by_idempotency_key(self.org_id, key)
        if existing is None:
            return None
        if existing.request_fingerprint != fingerprint:
            raise AppError(
                409,
                "idempotency_conflict",
                "This Idempotency-Key was used with a different request.",
            )
        return existing

    async def _service(self, service_id: uuid.UUID) -> Service:
        service = await self.services.get(self.org_id, service_id)
        if service is None:
            raise AppError(404, "not_found", "Service not found.")
        return service

    async def _active_service(self, service_id: uuid.UUID) -> Service:
        service = await self._service(service_id)
        if not service.is_active:
            raise AppError(422, "service_inactive", "This service is not bookable right now.")
        return service

    async def _eligible_staff(self, service: Service, staff_id: uuid.UUID) -> None:
        eligible = await self.staff.eligible_for_service(self.org_id, service.id)
        if staff_id not in {s.id for s in eligible}:
            raise AppError(422, "staff_not_eligible", "This person does not offer that service.")

    async def _customer(self, data: CustomerInput) -> Customer:
        email = data.email.lower() if data.email else None
        customer = await self.customers.get_by_email(self.org_id, email) if email else None
        if customer is None:
            customer = await self.customers.add(
                Customer(
                    organization_id=self.org_id,
                    name=data.name,
                    email=email,
                    phone=data.phone,
                )
            )
        if data.consent and customer.consent_given_at is None:
            customer.consent_given_at = datetime.now(UTC)
        return customer

    async def _advisory_lock(self, kind: str, ident: str) -> None:
        await advisory_lock(self.db, self.org_id, kind, ident)

    async def _lock_and_recheck(
        self,
        candidates: list[Slot],
        service: Service,
        start: datetime,
        staff_id: uuid.UUID | None,
        *,
        enforce_lead_time: bool,
        exclude_appointment_id: uuid.UUID | None = None,
    ) -> list[Slot]:
        """Lock the candidates (always in id order, so lockers cannot deadlock), then re-check.

        Availability read before the lock may be stale; once we hold the locks, no other booking
        for these people can commit until we do. The exclusion constraint remains the backstop.
        """
        await lock_staff(self.db, self.org_id, [c.staff_id for c in candidates])
        fresh = await self.availability.slots_at(
            service,
            start,
            staff_id=staff_id,
            enforce_lead_time=enforce_lead_time,
            exclude_appointment_id=exclude_appointment_id,
        )
        if not fresh:
            raise _slot_unavailable()
        return fresh

    async def _confirmed(
        self, appointment_id: uuid.UUID, scope: AccessScope | None = None
    ) -> Appointment:
        appointment = await self.appointments.get(self.org_id, appointment_id, for_update=True)
        if appointment is None or (
            scope is not None
            and not scope.allows_appointment(appointment.staff_id, appointment.location_id)
        ):
            raise AppError(404, "not_found", "Appointment not found.")
        if appointment.status != AppointmentStatus.CONFIRMED:
            raise AppError(409, "invalid_state", f"This appointment is {appointment.status.value}.")
        return appointment

    def _check_notice(
        self, appointment: Appointment, service: Service, actor: Actor, verb: str
    ) -> None:
        if actor == Actor.STAFF:
            return
        deadline = appointment.start_at - timedelta(hours=service.cancellation_window_hours)
        if datetime.now(UTC) >= deadline:
            raise AppError(
                403,
                "policy_window",
                f"Appointments can only be changed up to {service.cancellation_window_hours} hours "
                f"before they start. Contact the business to {verb} this one.",
            )

    async def _history(
        self,
        appointment: Appointment,
        from_status: AppointmentStatus | None,
        user: User | None,
        note: str,
    ) -> None:
        await self.appointments.add_history(
            AppointmentStatusHistory(
                organization_id=self.org_id,
                appointment_id=appointment.id,
                from_status=from_status.value if from_status else None,
                to_status=appointment.status.value,
                note=note,
                actor_user_id=user.id if user else None,
            )
        )
