import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.booking import (
    Appointment,
    AppointmentStatus,
    AppointmentStatusHistory,
    Customer,
)


class CustomerRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list(self, org_id: uuid.UUID) -> list[Customer]:
        result = await self.db.execute(
            select(Customer).where(Customer.organization_id == org_id).order_by(Customer.name)
        )
        return list(result.scalars())

    async def get(self, org_id: uuid.UUID, customer_id: uuid.UUID) -> Customer | None:
        result = await self.db.execute(
            select(Customer).where(Customer.organization_id == org_id, Customer.id == customer_id)
        )
        return result.scalar_one_or_none()

    async def get_by_email(self, org_id: uuid.UUID, email: str) -> Customer | None:
        result = await self.db.execute(
            select(Customer)
            .where(Customer.organization_id == org_id, Customer.email == email.lower())
            .order_by(Customer.created_at)
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def add(self, customer: Customer) -> Customer:
        self.db.add(customer)
        await self.db.flush()
        return customer


class AppointmentRepository:
    """Every method filters by `org_id`."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(
        self, org_id: uuid.UUID, appointment_id: uuid.UUID, *, for_update: bool = False
    ) -> Appointment | None:
        query = select(Appointment).where(
            Appointment.organization_id == org_id, Appointment.id == appointment_id
        )
        if for_update:
            query = query.with_for_update()  # serialises cancel/reschedule on one appointment
        result = await self.db.execute(query)
        return result.scalar_one_or_none()

    async def for_customer(self, org_id: uuid.UUID, customer_id: uuid.UUID) -> list[Appointment]:
        result = await self.db.execute(
            select(Appointment)
            .where(Appointment.organization_id == org_id, Appointment.customer_id == customer_id)
            .order_by(Appointment.start_at)
        )
        return list(result.scalars())

    async def get_by_idempotency_key(self, org_id: uuid.UUID, key: str) -> Appointment | None:
        result = await self.db.execute(
            select(Appointment).where(
                Appointment.organization_id == org_id, Appointment.idempotency_key == key
            )
        )
        return result.scalar_one_or_none()

    async def search(
        self,
        org_id: uuid.UUID,
        start: datetime | None,
        end: datetime | None,
        staff_id: uuid.UUID | None,
        status: AppointmentStatus | None,
    ) -> list[Appointment]:
        query = select(Appointment).where(Appointment.organization_id == org_id)
        if start is not None:
            query = query.where(Appointment.end_at > start)
        if end is not None:
            query = query.where(Appointment.start_at < end)
        if staff_id is not None:
            query = query.where(Appointment.staff_id == staff_id)
        if status is not None:
            query = query.where(Appointment.status == status)
        result = await self.db.execute(query.order_by(Appointment.start_at).limit(500))
        return list(result.scalars())

    async def blocked_ranges(
        self,
        org_id: uuid.UUID,
        staff_ids: list[uuid.UUID],
        start: datetime,
        end: datetime,
        exclude_id: uuid.UUID | None = None,
    ) -> list[Appointment]:
        query = select(Appointment).where(
            Appointment.organization_id == org_id,
            Appointment.staff_id.in_(staff_ids),
            Appointment.status == AppointmentStatus.CONFIRMED,
            Appointment.blocked_start < end,
            Appointment.blocked_end > start,
        )
        if exclude_id is not None:
            query = query.where(Appointment.id != exclude_id)
        return list((await self.db.execute(query)).scalars())

    async def day_load(
        self, org_id: uuid.UUID, staff_ids: list[uuid.UUID], start: datetime, end: datetime
    ) -> dict[uuid.UUID, int]:
        result = await self.db.execute(
            select(Appointment.staff_id, func.count())
            .where(
                Appointment.organization_id == org_id,
                Appointment.staff_id.in_(staff_ids),
                Appointment.status == AppointmentStatus.CONFIRMED,
                Appointment.start_at >= start,
                Appointment.start_at < end,
            )
            .group_by(Appointment.staff_id)
        )
        return {staff_id: count for staff_id, count in result.all()}

    async def exists_at_location(self, org_id: uuid.UUID, location_id: uuid.UUID) -> bool:
        """Any appointment at the branch, past or future, in any status."""
        result = await self.db.execute(
            select(Appointment.id)
            .where(Appointment.organization_id == org_id, Appointment.location_id == location_id)
            .limit(1)
        )
        return result.first() is not None

    async def has_upcoming(
        self,
        org_id: uuid.UUID,
        location_ids: list[uuid.UUID],
        now: datetime,
        staff_id: uuid.UUID | None = None,
    ) -> bool:
        """A confirmed appointment that has not ended yet at one of the branches."""
        query = select(Appointment.id).where(
            Appointment.organization_id == org_id,
            Appointment.location_id.in_(location_ids),
            Appointment.status == AppointmentStatus.CONFIRMED,
            Appointment.end_at > now,
        )
        if staff_id is not None:
            query = query.where(Appointment.staff_id == staff_id)
        return (await self.db.execute(query.limit(1))).first() is not None

    async def add(self, appointment: Appointment) -> Appointment:
        self.db.add(appointment)
        await self.db.flush()
        return appointment

    async def add_history(self, entry: AppointmentStatusHistory) -> None:
        self.db.add(entry)
        await self.db.flush()
