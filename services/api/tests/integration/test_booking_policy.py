from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.db.session import get_engine
from app.schemas.appointment import AppointmentCreate, AppointmentReschedule
from app.services.appointments import Actor, AppointmentService
from tests.helpers import make_salon

pytestmark = pytest.mark.integration

ALL_DAY = [{"weekday": d, "start_time": "00:00:00", "end_time": "23:59:00"} for d in range(7)]


def _quarter_hours_from_now(hours: float) -> datetime:
    target = datetime.now(UTC) + timedelta(hours=hours)
    return target.replace(minute=(target.minute // 15) * 15, second=0, microsecond=0) + timedelta(
        minutes=15
    )


async def _setup(client: AsyncClient) -> tuple[AsyncSession, AppointmentService, str, str]:
    salon = await make_salon(
        client, lead_time_minutes=120, cancellation_window_hours=24, max_advance_days=30
    )
    await client.put(f"/api/v1/staff/{salon.staff_id}/availability", json={"rules": ALL_DAY})
    session = AsyncSession(get_engine(), expire_on_commit=False)
    return (
        session,
        AppointmentService(session, __import__("uuid").UUID(salon.org_id), "Asia/Kolkata"),
        salon.service_id,
        salon.staff_id,
    )


def _create(service_id: str, start: datetime) -> AppointmentCreate:
    return AppointmentCreate.model_validate(
        {"service_id": service_id, "start_at": start, "customer": {"name": "Walk In"}}
    )


async def test_customers_must_book_after_the_lead_time_but_staff_may_not_be_blocked(
    client: AsyncClient,
) -> None:
    session, service, service_id, _ = await _setup(client)
    async with session:
        soon = _quarter_hours_from_now(1)  # inside the 2-hour notice period
        with pytest.raises(AppError) as blocked:
            await service.create(_create(service_id, soon), actor=Actor.CUSTOMER)
        assert blocked.value.code == "slot_unavailable"

        walk_in = await service.create(_create(service_id, soon), actor=Actor.STAFF)
        assert walk_in.start_at == soon

        later = _quarter_hours_from_now(3)
        assert (
            await service.create(_create(service_id, later), actor=Actor.CUSTOMER)
        ).start_at == later


async def test_customers_cannot_book_beyond_the_booking_horizon(client: AsyncClient) -> None:
    session, service, service_id, _ = await _setup(client)
    async with session:
        far = _quarter_hours_from_now(24 * 45)
        with pytest.raises(AppError) as err:
            await service.create(_create(service_id, far), actor=Actor.CUSTOMER)
        assert err.value.code == "slot_unavailable"


async def test_customers_cannot_cancel_or_move_inside_the_window_but_staff_can(
    client: AsyncClient,
) -> None:
    session, service, service_id, _ = await _setup(client)
    async with session:
        soon = await service.create(
            _create(service_id, _quarter_hours_from_now(3)), actor=Actor.STAFF
        )
        for attempt in (
            service.cancel(soon.id, None, actor=Actor.CUSTOMER),
            service.reschedule(
                soon.id,
                AppointmentReschedule(start_at=_quarter_hours_from_now(5)),
                actor=Actor.CUSTOMER,
            ),
        ):
            with pytest.raises(AppError) as err:
                await attempt
            assert err.value.code == "policy_window"
            assert err.value.status_code == 403

        assert (
            await service.cancel(soon.id, "front desk", actor=Actor.STAFF)
        ).status.value == "cancelled"


async def test_customers_can_change_appointments_outside_the_window(client: AsyncClient) -> None:
    session, service, service_id, _ = await _setup(client)
    async with session:
        far = await service.create(
            _create(service_id, _quarter_hours_from_now(24 * 5)), actor=Actor.STAFF
        )
        moved = await service.reschedule(
            far.id,
            AppointmentReschedule(start_at=_quarter_hours_from_now(24 * 6)),
            actor=Actor.CUSTOMER,
        )
        assert moved.start_at == _quarter_hours_from_now(24 * 6)
        assert (
            await service.cancel(far.id, None, actor=Actor.CUSTOMER)
        ).status.value == "cancelled"
