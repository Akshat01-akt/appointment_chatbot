from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Role
from app.db.session import get_session
from app.dependencies.auth import TenantContext, get_tenant_context
from app.repositories.masters import MasterRepository
from app.schemas.masters import QualificationOut, RoleOut, SpecialtyOut, StarterServiceOut

router = APIRouter(prefix="/masters", tags=["masters"])

_ROLE_LABELS: dict[Role, str] = {
    Role.OWNER: "Owner",
    Role.CLINIC_ADMIN: "Clinic admin",
    Role.BRANCH_ADMIN: "Branch admin",
    Role.DOCTOR: "Doctor",
    Role.RECEPTIONIST: "Receptionist",
}


@router.get("/specialties")
async def list_specialties(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_session),
) -> list[SpecialtyOut]:
    repo = MasterRepository(db)
    specialties = await repo.specialties_for(ctx.org_id)
    starters = await repo.starter_services_for([s.id for s in specialties])
    out: list[SpecialtyOut] = []
    for specialty in specialties:
        item = SpecialtyOut.model_validate(specialty)
        item.starter_services = [
            StarterServiceOut.model_validate(x) for x in starters if x.specialty_id == specialty.id
        ]
        out.append(item)
    return out


@router.get("/qualifications")
async def list_qualifications(
    ctx: TenantContext = Depends(get_tenant_context),
    db: AsyncSession = Depends(get_session),
) -> list[QualificationOut]:
    return [
        QualificationOut.model_validate(q)
        for q in await MasterRepository(db).qualifications_for(ctx.org_id)
    ]


@router.get("/roles")
async def list_roles(_: TenantContext = Depends(get_tenant_context)) -> list[RoleOut]:
    return [RoleOut(value=r.value, label=label) for r, label in _ROLE_LABELS.items()]
