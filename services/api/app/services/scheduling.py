import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scheduling import Service
from app.repositories.appointments import AppointmentRepository
from app.repositories.scheduling import AvailabilityRepository, StaffRepository
from app.services.availability import (
    Period,
    ServiceRules,
    Slot,
    StaffSchedule,
    WorkingInterval,
    compute_slots,
    local_day_bounds,
)


def rules_for(service: Service, *, enforce_lead_time: bool) -> ServiceRules:
    return ServiceRules(
        duration=timedelta(minutes=service.duration_minutes),
        buffer_before=timedelta(minutes=service.buffer_before_minutes),
        buffer_after=timedelta(minutes=service.buffer_after_minutes),
        lead_time=timedelta(minutes=service.lead_time_minutes if enforce_lead_time else 0),
        max_advance=timedelta(days=service.max_advance_days),
    )


class AvailabilityService:
    """Loads one organization's schedules and asks the pure engine for slots."""

    def __init__(self, db: AsyncSession, org_id: uuid.UUID, timezone: str) -> None:
        self.org_id = org_id
        self.tz = ZoneInfo(timezone)
        self.staff = StaffRepository(db)
        self.availability = AvailabilityRepository(db)
        self.appointments = AppointmentRepository(db)

    def local_date(self, moment: datetime) -> date:
        return moment.astimezone(self.tz).date()

    async def slots(
        self,
        service: Service,
        day: date,
        *,
        staff_id: uuid.UUID | None = None,
        enforce_lead_time: bool = True,
        exclude_appointment_id: uuid.UUID | None = None,
        now: datetime | None = None,
    ) -> list[Slot]:
        eligible = await self.staff.eligible_for_service(self.org_id, service.id)
        if staff_id is not None:
            eligible = [s for s in eligible if s.id == staff_id]
        if not eligible:
            return []

        ids = [s.id for s in eligible]
        window = local_day_bounds(day, self.tz)
        rules = await self.availability.rules(self.org_id, ids)
        exceptions = await self.availability.exceptions(self.org_id, ids, window.start, window.end)
        busy = await self.appointments.blocked_ranges(
            self.org_id, ids, window.start, window.end, exclude_appointment_id
        )

        schedules = [
            StaffSchedule(
                staff_id=s.id,
                intervals=[
                    WorkingInterval(r.weekday, r.start_time, r.end_time)
                    for r in rules
                    if r.staff_id == s.id
                ],
                exceptions=[
                    Period(e.starts_at, e.ends_at) for e in exceptions if e.staff_id == s.id
                ],
                busy=[Period(a.blocked_start, a.blocked_end) for a in busy if a.staff_id == s.id],
            )
            for s in eligible
        ]
        return compute_slots(
            day,
            self.tz,
            rules_for(service, enforce_lead_time=enforce_lead_time),
            schedules,
            now or datetime.now(UTC),
        )

    async def staff_free_at(
        self,
        service: Service,
        start: datetime,
        *,
        staff_id: uuid.UUID | None = None,
        enforce_lead_time: bool = True,
        exclude_appointment_id: uuid.UUID | None = None,
    ) -> list[uuid.UUID]:
        """Eligible staff who can start `service` exactly at `start`, least busy that day first."""
        start = start.astimezone(UTC)
        day = self.local_date(start)
        slots = await self.slots(
            service,
            day,
            staff_id=staff_id,
            enforce_lead_time=enforce_lead_time,
            exclude_appointment_id=exclude_appointment_id,
        )
        free = [s.staff_id for s in slots if s.start == start]
        if len(free) < 2:
            return free
        bounds = local_day_bounds(day, self.tz)
        load = await self.appointments.day_load(self.org_id, free, bounds.start, bounds.end)
        return sorted(free, key=lambda sid: (load.get(sid, 0), str(sid)))
