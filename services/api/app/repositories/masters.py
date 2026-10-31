import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.masters import Qualification, Specialty, SpecialtyStarterService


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
