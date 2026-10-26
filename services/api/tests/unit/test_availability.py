import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.services.availability import (
    Period,
    ServiceRules,
    StaffSchedule,
    WorkingInterval,
    blocked_period,
    compute_slots,
    local_day_bounds,
)

KOLKATA = ZoneInfo("Asia/Kolkata")
NEW_YORK = ZoneInfo("America/New_York")
STAFF = uuid.uuid4()
OTHER = uuid.uuid4()
BRANCH = uuid.uuid4()
BRANCH_B = uuid.uuid4()
LONG_AGO = datetime(2020, 1, 1, tzinfo=UTC)

HAIRCUT = ServiceRules(
    duration=timedelta(minutes=30),
    buffer_before=timedelta(0),
    buffer_after=timedelta(0),
    lead_time=timedelta(0),
    max_advance=timedelta(days=36500),
)


def rules(**overrides: timedelta) -> ServiceRules:
    return ServiceRules(**{**HAIRCUT.__dict__, **overrides})


def schedule(
    intervals: list[WorkingInterval],
    exceptions: list[Period] | None = None,
    busy: list[Period] | None = None,
    staff_id: uuid.UUID = STAFF,
) -> StaffSchedule:
    return StaffSchedule(staff_id, intervals, exceptions or [], busy or [])


def local(day: date, hh: int, mm: int, tz: ZoneInfo = KOLKATA) -> datetime:
    return datetime.combine(day, time(hh, mm), tzinfo=tz).astimezone(UTC)


MONDAY = date(2030, 1, 7)  # a Monday
NINE_TO_ONE = WorkingInterval(0, time(9, 0), time(13, 0), BRANCH)


def starts(slots) -> list[datetime]:  # type: ignore[no-untyped-def]
    return [s.start for s in slots]


def test_slots_fill_working_hours_on_a_quarter_hour_grid() -> None:
    slots = compute_slots(MONDAY, KOLKATA, HAIRCUT, [schedule([NINE_TO_ONE])], LONG_AGO)
    assert slots[0].start == local(MONDAY, 9, 0)
    assert slots[-1].start == local(MONDAY, 12, 30)  # last 30-minute slot ending at 13:00
    assert len(slots) == 15
    assert all(s.end - s.start == timedelta(minutes=30) for s in slots)


def test_nothing_offered_on_a_day_without_hours() -> None:
    tuesday = MONDAY + timedelta(days=1)
    assert compute_slots(tuesday, KOLKATA, HAIRCUT, [schedule([NINE_TO_ONE])], LONG_AGO) == []


def test_gap_between_intervals_is_a_break() -> None:
    morning = WorkingInterval(0, time(9, 0), time(12, 0), BRANCH)
    afternoon = WorkingInterval(0, time(13, 0), time(15, 0), BRANCH)
    slots = compute_slots(MONDAY, KOLKATA, HAIRCUT, [schedule([morning, afternoon])], LONG_AGO)
    got = starts(slots)
    assert local(MONDAY, 12, 0) not in got and local(MONDAY, 12, 30) not in got
    assert local(MONDAY, 11, 30) in got and local(MONDAY, 13, 0) in got


def test_service_longer_than_remaining_time_is_not_offered() -> None:
    ninety = rules(duration=timedelta(minutes=90))
    got = starts(compute_slots(MONDAY, KOLKATA, ninety, [schedule([NINE_TO_ONE])], LONG_AGO))
    assert got[-1] == local(MONDAY, 11, 30)  # 11:30 + 90 min = 13:00


def test_leave_period_blocks_overlapping_slots_only() -> None:
    leave = Period(local(MONDAY, 10, 0), local(MONDAY, 11, 0))
    got = starts(
        compute_slots(MONDAY, KOLKATA, HAIRCUT, [schedule([NINE_TO_ONE], [leave])], LONG_AGO)
    )
    assert local(MONDAY, 9, 30) in got  # ends exactly when leave starts
    assert local(MONDAY, 9, 45) not in got
    assert local(MONDAY, 10, 30) not in got
    assert local(MONDAY, 11, 0) in got


def test_existing_appointment_blocks_its_range() -> None:
    busy = [Period(local(MONDAY, 10, 0), local(MONDAY, 10, 30))]
    got = starts(
        compute_slots(MONDAY, KOLKATA, HAIRCUT, [schedule([NINE_TO_ONE], busy=busy)], LONG_AGO)
    )
    assert local(MONDAY, 10, 0) not in got
    assert local(MONDAY, 9, 45) not in got
    assert local(MONDAY, 9, 30) in got and local(MONDAY, 10, 30) in got


def test_buffers_widen_what_a_new_booking_blocks() -> None:
    buffered = rules(buffer_before=timedelta(minutes=15), buffer_after=timedelta(minutes=15))
    # An existing booking already includes its own buffers: 9:45 - 10:45.
    busy = [Period(local(MONDAY, 9, 45), local(MONDAY, 10, 45))]
    got = starts(
        compute_slots(MONDAY, KOLKATA, buffered, [schedule([NINE_TO_ONE], busy=busy)], LONG_AGO)
    )
    # A slot starting at s blocks [s - 15min, s + 45min); it must not overlap 9:45-10:45.
    assert local(MONDAY, 9, 0) in got  # blocks 8:45-9:45, touching but not overlapping
    assert local(MONDAY, 9, 15) not in got
    assert local(MONDAY, 10, 45) not in got
    assert local(MONDAY, 11, 0) in got  # blocks 10:45-11:45


def test_blocked_period_includes_buffers() -> None:
    buffered = rules(buffer_before=timedelta(minutes=10), buffer_after=timedelta(minutes=5))
    start = local(MONDAY, 10, 0)
    p = blocked_period(start, buffered)
    assert p.start == start - timedelta(minutes=10)
    assert p.end == start + timedelta(minutes=35)


def test_lead_time_and_horizon_are_enforced() -> None:
    now = local(MONDAY, 10, 0)
    r = rules(lead_time=timedelta(hours=2), max_advance=timedelta(hours=3))
    got = starts(compute_slots(MONDAY, KOLKATA, r, [schedule([NINE_TO_ONE])], now))
    assert got[0] == local(MONDAY, 12, 0)  # 10:00 now + 2h notice
    assert got[-1] == local(MONDAY, 12, 30)  # nothing later than now + 3h except none ends later


def test_past_times_are_never_offered() -> None:
    now = local(MONDAY, 11, 0)
    got = starts(compute_slots(MONDAY, KOLKATA, HAIRCUT, [schedule([NINE_TO_ONE])], now))
    assert min(got) >= now


def test_two_staff_return_separate_slots_for_the_same_time() -> None:
    slots = compute_slots(
        MONDAY,
        KOLKATA,
        HAIRCUT,
        [schedule([NINE_TO_ONE]), schedule([NINE_TO_ONE], staff_id=OTHER)],
        LONG_AGO,
    )
    nine = [s for s in slots if s.start == local(MONDAY, 9, 0)]
    assert {s.staff_id for s in nine} == {STAFF, OTHER}


def test_slots_carry_the_branch_of_their_interval() -> None:
    slots = compute_slots(MONDAY, KOLKATA, HAIRCUT, [schedule([NINE_TO_ONE])], LONG_AGO)
    assert slots and {s.location_id for s in slots} == {BRANCH}


def test_doctor_at_two_branches_gets_slots_tagged_per_branch() -> None:
    at_a = WorkingInterval(0, time(9, 0), time(13, 0), BRANCH)
    at_b = WorkingInterval(0, time(14, 0), time(18, 0), BRANCH_B)
    slots = compute_slots(MONDAY, KOLKATA, HAIRCUT, [schedule([at_a, at_b])], LONG_AGO)
    by_start = {s.start: s.location_id for s in slots}
    assert by_start[local(MONDAY, 9, 0)] == BRANCH
    assert by_start[local(MONDAY, 12, 30)] == BRANCH
    assert by_start[local(MONDAY, 14, 0)] == BRANCH_B
    assert by_start[local(MONDAY, 17, 30)] == BRANCH_B
    assert local(MONDAY, 13, 0) not in by_start
    assert len(slots) == 30


def test_local_hours_follow_the_organization_timezone() -> None:
    slots = compute_slots(MONDAY, KOLKATA, HAIRCUT, [schedule([NINE_TO_ONE])], LONG_AGO)
    assert slots[0].start == datetime(2030, 1, 7, 3, 30, tzinfo=UTC)  # 09:00 IST = 03:30 UTC


def test_daylight_saving_shifts_the_utc_time_of_the_same_local_hour() -> None:
    interval = WorkingInterval(6, time(9, 0), time(10, 0), BRANCH)  # Sundays
    before = date(2030, 3, 10)  # day before US clocks go forward? DST starts 2030-03-10 (Sunday)
    winter = date(2030, 3, 3)
    summer = date(2030, 3, 17)
    s = schedule([interval])
    w = compute_slots(winter, NEW_YORK, HAIRCUT, [s], LONG_AGO)[0].start
    d = compute_slots(summer, NEW_YORK, HAIRCUT, [s], LONG_AGO)[0].start
    assert w == datetime(2030, 3, 3, 14, 0, tzinfo=UTC)  # EST, UTC-5
    assert d == datetime(2030, 3, 17, 13, 0, tzinfo=UTC)  # EDT, UTC-4
    assert before.weekday() == 6


def test_local_day_bounds_are_23_and_25_hours_on_dst_days() -> None:
    spring = local_day_bounds(date(2030, 3, 10), NEW_YORK)
    autumn = local_day_bounds(date(2030, 11, 3), NEW_YORK)
    assert spring.end - spring.start == timedelta(hours=23)
    assert autumn.end - autumn.start == timedelta(hours=25)
    normal = local_day_bounds(MONDAY, KOLKATA)
    assert normal.end - normal.start == timedelta(hours=24)
