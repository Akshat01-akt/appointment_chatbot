import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.location import Location
from app.models.masters import Qualification, Specialty
from app.models.scheduling import (
    AvailabilityException,
    Service,
    Staff,
    StaffAvailability,
    StaffLocation,
    StaffQualification,
    StaffService,
)


class ServiceRepository:
    """Every method filters by `org_id`."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_all(self, org_id: uuid.UUID) -> list[Service]:
        result = await self.db.execute(
            select(Service).where(Service.organization_id == org_id).order_by(Service.name)
        )
        return list(result.scalars())

    async def get(self, org_id: uuid.UUID, service_id: uuid.UUID) -> Service | None:
        result = await self.db.execute(
            select(Service).where(Service.organization_id == org_id, Service.id == service_id)
        )
        return result.scalar_one_or_none()

    async def count_in_org(self, org_id: uuid.UUID, ids: list[uuid.UUID]) -> int:
        result = await self.db.execute(
            select(Service.id).where(Service.organization_id == org_id, Service.id.in_(ids))
        )
        return len(result.scalars().all())

    async def names_lower(self, org_id: uuid.UUID) -> set[str]:
        result = await self.db.execute(
            select(func.lower(func.trim(Service.name))).where(Service.organization_id == org_id)
        )
        return set(result.scalars())

    async def add(self, service: Service) -> Service:
        self.db.add(service)
        await self.db.flush()
        return service

    async def delete(self, service: Service) -> None:
        await self.db.delete(service)
        await self.db.flush()


class StaffRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_all(self, org_id: uuid.UUID) -> list[Staff]:
        result = await self.db.execute(
            select(Staff).where(Staff.organization_id == org_id).order_by(Staff.name)
        )
        return list(result.scalars())

    async def get(self, org_id: uuid.UUID, staff_id: uuid.UUID) -> Staff | None:
        result = await self.db.execute(
            select(Staff).where(Staff.organization_id == org_id, Staff.id == staff_id)
        )
        return result.scalar_one_or_none()

    async def ids_in_org(self, org_id: uuid.UUID, ids: list[uuid.UUID]) -> set[uuid.UUID]:
        result = await self.db.execute(
            select(Staff.id).where(Staff.organization_id == org_id, Staff.id.in_(ids))
        )
        return set(result.scalars())

    async def add(self, staff: Staff) -> Staff:
        self.db.add(staff)
        await self.db.flush()
        return staff

    async def delete(self, staff: Staff) -> None:
        await self.db.delete(staff)
        await self.db.flush()

    async def service_ids(
        self, org_id: uuid.UUID, staff_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[uuid.UUID]]:
        result = await self.db.execute(
            select(StaffService.staff_id, StaffService.service_id).where(
                StaffService.organization_id == org_id, StaffService.staff_id.in_(staff_ids)
            )
        )
        mapping: dict[uuid.UUID, list[uuid.UUID]] = {sid: [] for sid in staff_ids}
        for staff_id, service_id in result.all():
            mapping[staff_id].append(service_id)
        return mapping

    async def set_services(
        self, org_id: uuid.UUID, staff_id: uuid.UUID, service_ids: list[uuid.UUID]
    ) -> None:
        await self.db.execute(
            delete(StaffService).where(
                StaffService.organization_id == org_id, StaffService.staff_id == staff_id
            )
        )
        for service_id in dict.fromkeys(service_ids):
            self.db.add(
                StaffService(organization_id=org_id, staff_id=staff_id, service_id=service_id)
            )
        await self.db.flush()

    async def add_services(
        self, org_id: uuid.UUID, staff_id: uuid.UUID, service_ids: list[uuid.UUID]
    ) -> None:
        for service_id in service_ids:
            self.db.add(
                StaffService(organization_id=org_id, staff_id=staff_id, service_id=service_id)
            )
        await self.db.flush()

    async def qualification_ids(
        self, org_id: uuid.UUID, staff_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[uuid.UUID]]:
        result = await self.db.execute(
            select(StaffQualification.staff_id, StaffQualification.qualification_id).where(
                StaffQualification.organization_id == org_id,
                StaffQualification.staff_id.in_(staff_ids),
            )
        )
        mapping: dict[uuid.UUID, list[uuid.UUID]] = {sid: [] for sid in staff_ids}
        for staff_id, qualification_id in result.all():
            mapping[staff_id].append(qualification_id)
        return mapping

    async def set_qualifications(
        self, org_id: uuid.UUID, staff_id: uuid.UUID, qualification_ids: list[uuid.UUID]
    ) -> None:
        await self.db.execute(
            delete(StaffQualification).where(
                StaffQualification.organization_id == org_id,
                StaffQualification.staff_id == staff_id,
            )
        )
        for qualification_id in dict.fromkeys(qualification_ids):
            self.db.add(
                StaffQualification(
                    organization_id=org_id, staff_id=staff_id, qualification_id=qualification_id
                )
            )
        await self.db.flush()

    async def specialty_names(self, specialty_ids: list[uuid.UUID]) -> dict[uuid.UUID, str]:
        result = await self.db.execute(
            select(Specialty.id, Specialty.name).where(Specialty.id.in_(specialty_ids))
        )
        return {sid: name for sid, name in result.all()}

    async def qualification_names(
        self, org_id: uuid.UUID, staff_ids: list[uuid.UUID]
    ) -> dict[uuid.UUID, list[str]]:
        result = await self.db.execute(
            select(StaffQualification.staff_id, Qualification.name)
            .join(Qualification, Qualification.id == StaffQualification.qualification_id)
            .where(
                StaffQualification.organization_id == org_id,
                StaffQualification.staff_id.in_(staff_ids),
            )
            .order_by(Qualification.name)
        )
        mapping: dict[uuid.UUID, list[str]] = {sid: [] for sid in staff_ids}
        for staff_id, name in result.all():
            mapping[staff_id].append(name)
        return mapping

    async def location_ids(self, org_id: uuid.UUID, staff_id: uuid.UUID) -> list[uuid.UUID]:
        result = await self.db.execute(
            select(StaffLocation.location_id)
            .join(Location, Location.id == StaffLocation.location_id)
            .where(StaffLocation.organization_id == org_id, StaffLocation.staff_id == staff_id)
            .order_by(Location.created_at, Location.id)
        )
        return list(result.scalars())

    async def ids_at_location(self, org_id: uuid.UUID, location_id: uuid.UUID) -> list[uuid.UUID]:
        result = await self.db.execute(
            select(StaffLocation.staff_id).where(
                StaffLocation.organization_id == org_id, StaffLocation.location_id == location_id
            )
        )
        return list(result.scalars())

    async def ids_at_locations(
        self, org_id: uuid.UUID, location_ids: frozenset[uuid.UUID]
    ) -> set[uuid.UUID]:
        result = await self.db.execute(
            select(StaffLocation.staff_id).where(
                StaffLocation.organization_id == org_id,
                StaffLocation.location_id.in_(location_ids),
            )
        )
        return set(result.scalars())

    async def set_locations(
        self, org_id: uuid.UUID, staff_id: uuid.UUID, location_ids: list[uuid.UUID]
    ) -> None:
        """Callers must have checked that every location belongs to `org_id`."""
        await self.db.execute(
            delete(StaffLocation).where(
                StaffLocation.organization_id == org_id, StaffLocation.staff_id == staff_id
            )
        )
        for location_id in dict.fromkeys(location_ids):
            self.db.add(
                StaffLocation(organization_id=org_id, staff_id=staff_id, location_id=location_id)
            )
        await self.db.flush()

    async def eligible_for_service(self, org_id: uuid.UUID, service_id: uuid.UUID) -> list[Staff]:
        result = await self.db.execute(
            select(Staff)
            .join(StaffService, StaffService.staff_id == Staff.id)
            .where(
                Staff.organization_id == org_id,
                Staff.is_active.is_(True),
                StaffService.service_id == service_id,
            )
            .order_by(Staff.name, Staff.id)
        )
        return list(result.scalars())


class AvailabilityRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def rules(
        self, org_id: uuid.UUID, staff_ids: list[uuid.UUID], *, active_branches_only: bool = False
    ) -> list[StaffAvailability]:
        query = select(StaffAvailability).where(
            StaffAvailability.organization_id == org_id,
            StaffAvailability.staff_id.in_(staff_ids),
        )
        if active_branches_only:
            query = query.join(Location, Location.id == StaffAvailability.location_id).where(
                Location.is_active.is_(True)
            )
        result = await self.db.execute(
            query.order_by(StaffAvailability.weekday, StaffAvailability.start_time)
        )
        return list(result.scalars())

    async def delete_rules_at(
        self, org_id: uuid.UUID, staff_id: uuid.UUID, location_ids: list[uuid.UUID]
    ) -> None:
        await self.db.execute(
            delete(StaffAvailability).where(
                StaffAvailability.organization_id == org_id,
                StaffAvailability.staff_id == staff_id,
                StaffAvailability.location_id.in_(location_ids),
            )
        )

    async def replace_rules(
        self, org_id: uuid.UUID, staff_id: uuid.UUID, rules: list[StaffAvailability]
    ) -> None:
        await self.db.execute(
            delete(StaffAvailability).where(
                StaffAvailability.organization_id == org_id, StaffAvailability.staff_id == staff_id
            )
        )
        self.db.add_all(rules)
        await self.db.flush()

    async def exceptions(
        self, org_id: uuid.UUID, staff_ids: list[uuid.UUID], start: datetime, end: datetime
    ) -> list[AvailabilityException]:
        result = await self.db.execute(
            select(AvailabilityException).where(
                AvailabilityException.organization_id == org_id,
                AvailabilityException.staff_id.in_(staff_ids),
                AvailabilityException.starts_at < end,
                AvailabilityException.ends_at > start,
            )
        )
        return list(result.scalars())

    async def list_exceptions(
        self, org_id: uuid.UUID, staff_id: uuid.UUID
    ) -> list[AvailabilityException]:
        result = await self.db.execute(
            select(AvailabilityException)
            .where(
                AvailabilityException.organization_id == org_id,
                AvailabilityException.staff_id == staff_id,
            )
            .order_by(AvailabilityException.starts_at)
        )
        return list(result.scalars())

    async def get_exception(
        self, org_id: uuid.UUID, staff_id: uuid.UUID, exception_id: uuid.UUID
    ) -> AvailabilityException | None:
        result = await self.db.execute(
            select(AvailabilityException).where(
                AvailabilityException.organization_id == org_id,
                AvailabilityException.staff_id == staff_id,
                AvailabilityException.id == exception_id,
            )
        )
        return result.scalar_one_or_none()

    async def add_exception(self, exc: AvailabilityException) -> AvailabilityException:
        self.db.add(exc)
        await self.db.flush()
        return exc

    async def delete_exception(self, exc: AvailabilityException) -> None:
        await self.db.delete(exc)
        await self.db.flush()
