import uuid

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.masters import Qualification, Specialty, SpecialtyStarterService
from app.models.scheduling import Staff, StaffQualification


class MasterRepository:
    """Masters are shared (organization_id NULL) or private to one clinic."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def specialties_for(self, org_id: uuid.UUID) -> list[Specialty]:
        result = await self.db.execute(
            select(Specialty)
            .where(or_(Specialty.organization_id.is_(None), Specialty.organization_id == org_id))
            .order_by(Specialty.name)
        )
        return list(result.scalars())

    async def starter_services_for(
        self, specialty_ids: list[uuid.UUID]
    ) -> list[SpecialtyStarterService]:
        result = await self.db.execute(
            select(SpecialtyStarterService)
            .where(SpecialtyStarterService.specialty_id.in_(specialty_ids))
            .order_by(SpecialtyStarterService.name)
        )
        return list(result.scalars())

    async def qualifications_for(self, org_id: uuid.UUID) -> list[Qualification]:
        result = await self.db.execute(
            select(Qualification)
            .where(
                or_(
                    Qualification.organization_id.is_(None), Qualification.organization_id == org_id
                )
            )
            .order_by(Qualification.name)
        )
        return list(result.scalars())

    async def name_taken(
        self,
        model: type[Specialty] | type[Qualification],
        org_id: uuid.UUID,
        name: str,
        exclude_id: uuid.UUID | None = None,
    ) -> bool:
        """True if `name` equals (trimmed, case-insensitive) a shared row or this clinic's own."""
        query = select(model.id).where(
            or_(model.organization_id.is_(None), model.organization_id == org_id),
            func.lower(func.trim(model.name)) == name.strip().lower(),
        )
        if exclude_id is not None:
            query = query.where(model.id != exclude_id)
        return (await self.db.execute(query.limit(1))).first() is not None

    async def get_specialty(self, org_id: uuid.UUID, specialty_id: uuid.UUID) -> Specialty | None:
        """A shared row or one of this clinic's own; another clinic's row is None."""
        result = await self.db.execute(
            select(Specialty).where(
                Specialty.id == specialty_id,
                or_(Specialty.organization_id.is_(None), Specialty.organization_id == org_id),
            )
        )
        return result.scalar_one_or_none()

    async def get_qualification(
        self, org_id: uuid.UUID, qualification_id: uuid.UUID
    ) -> Qualification | None:
        result = await self.db.execute(
            select(Qualification).where(
                Qualification.id == qualification_id,
                or_(
                    Qualification.organization_id.is_(None),
                    Qualification.organization_id == org_id,
                ),
            )
        )
        return result.scalar_one_or_none()

    async def add(self, row: Specialty | Qualification) -> None:
        self.db.add(row)
        await self.db.flush()

    async def replace_starter_services(
        self, specialty_id: uuid.UUID, services: list[SpecialtyStarterService]
    ) -> None:
        await self.db.execute(
            delete(SpecialtyStarterService).where(
                SpecialtyStarterService.specialty_id == specialty_id
            )
        )
        self.db.add_all(services)
        await self.db.flush()

    async def specialty_in_use(self, specialty_id: uuid.UUID) -> bool:
        """Whether any doctor uses this specialty."""
        result = await self.db.execute(
            select(Staff.id).where(Staff.specialty_id == specialty_id).limit(1)
        )
        return result.first() is not None

    async def qualification_in_use(self, qualification_id: uuid.UUID) -> bool:
        """Whether any doctor holds this qualification."""
        result = await self.db.execute(
            select(StaffQualification.staff_id)
            .where(StaffQualification.qualification_id == qualification_id)
            .limit(1)
        )
        return result.first() is not None

    async def delete_row(self, row: Specialty | Qualification) -> None:
        await self.db.delete(row)
        await self.db.flush()
