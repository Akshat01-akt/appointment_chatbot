"""Availability engine: pure functions, no database access.

Weekly working hours are local time in the organization's timezone. Each date is converted to UTC
separately, so daylight-saving changes are handled. A slot is offered only if it fits inside a
working interval, respects the service's lead time and booking horizon, does not touch a leave
period, and its buffered range does not overlap another confirmed appointment. Each slot carries
the branch of the interval it came from.
"""

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

SLOT_STEP = timedelta(minutes=15)


@dataclass(frozen=True)
class WorkingInterval:
    weekday: int  # 0 = Monday
    start: time
    end: time
    location_id: uuid.UUID  # the branch the staff member works at during this interval


@dataclass(frozen=True)
class Period:
    start: datetime  # timezone-aware
    end: datetime

    def overlaps(self, other: "Period") -> bool:
        return self.start < other.end and other.start < self.end


@dataclass(frozen=True)
class StaffSchedule:
    staff_id: uuid.UUID
    intervals: Sequence[WorkingInterval]
    exceptions: Sequence[Period]  # leave, holidays
    busy: Sequence[Period]  # buffered ranges of confirmed appointments


@dataclass(frozen=True)
class ServiceRules:
    duration: timedelta
    buffer_before: timedelta
    buffer_after: timedelta
    lead_time: timedelta
    max_advance: timedelta


@dataclass(frozen=True)
class Slot:
    staff_id: uuid.UUID
    start: datetime  # UTC
    end: datetime
    location_id: uuid.UUID

    @property
    def period(self) -> Period:
        return Period(self.start, self.end)


def local_day_bounds(day: date, tz: ZoneInfo) -> Period:
    """The UTC span of one local calendar day (23 or 25 hours on daylight-saving changes)."""
    start = datetime.combine(day, time.min, tzinfo=tz).astimezone(UTC)
    end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=tz).astimezone(UTC)
    return Period(start, end)


def blocked_period(start: datetime, rules: ServiceRules) -> Period:
    """The range an appointment starting at `start` occupies, buffers included."""
    return Period(start - rules.buffer_before, start + rules.duration + rules.buffer_after)


def compute_slots(
    day: date,
    tz: ZoneInfo,
    rules: ServiceRules,
    schedules: Sequence[StaffSchedule],
    now: datetime,
) -> list[Slot]:
    earliest = now + rules.lead_time
    latest = now + rules.max_advance
    slots: list[Slot] = []

    for schedule in schedules:
        for interval in schedule.intervals:
            if interval.weekday != day.weekday():
                continue
            window_start = datetime.combine(day, interval.start, tzinfo=tz).astimezone(UTC)
            window_end = datetime.combine(day, interval.end, tzinfo=tz).astimezone(UTC)

            start = window_start
            while start + rules.duration <= window_end:
                slot = Slot(schedule.staff_id, start, start + rules.duration, interval.location_id)
                if (
                    earliest <= start <= latest
                    and not any(slot.period.overlaps(e) for e in schedule.exceptions)
                    and not any(blocked_period(start, rules).overlaps(b) for b in schedule.busy)
                ):
                    slots.append(slot)
                start += SLOT_STEP

    return sorted(slots, key=lambda s: (s.start, str(s.staff_id)))
