from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from app.services.reminders import Due, reminder_times

KOLKATA = "Asia/Kolkata"


def utc(hour: int, minute: int = 0) -> datetime:
    """A wall-clock time in Asia/Kolkata on 2026-11-10, as UTC."""
    return datetime(2026, 11, 10, hour, minute, tzinfo=ZoneInfo(KOLKATA)).astimezone(UTC)


def local(due: list[Due]) -> list[tuple[str, str]]:
    return [(d.kind, d.at.astimezone(ZoneInfo(KOLKATA)).strftime("%H:%M")) for d in due]


def test_three_reminders_morning_halfway_and_start() -> None:
    assert local(reminder_times(utc(14), KOLKATA)) == [
        ("morning", "08:00"),
        ("midway", "11:00"),
        ("start", "14:00"),
    ]


def test_midway_is_the_midpoint_for_a_late_visit() -> None:
    assert local(reminder_times(utc(17, 30), KOLKATA))[1] == ("midway", "12:45")


def test_visit_within_an_hour_of_the_morning_only_gets_the_start_reminder() -> None:
    assert local(reminder_times(utc(8, 30), KOLKATA)) == [("start", "08:30")]
    assert local(reminder_times(utc(7), KOLKATA)) == [("start", "07:00")]


def test_visit_exactly_an_hour_after_the_morning_gets_all_three() -> None:
    assert len(reminder_times(utc(9), KOLKATA)) == 3
