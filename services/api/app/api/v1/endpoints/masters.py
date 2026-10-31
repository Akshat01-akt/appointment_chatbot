import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import APIRouter, Depends, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.permissions import Permission, Role
from app.db.session import get_session
from app.dependencies.auth import TenantContext, get_tenant_context, require_permission
from app.models.masters import Qualification, Specialty, SpecialtyStarterService
from app.repositories.masters import MasterRepository
from app.schemas.masters import (
    QualificationCreate,
    QualificationOut,
    RoleOut,
    SpecialtyCreate,
    SpecialtyOut,
    SpecialtyUpdate,
    StarterServiceIn,
    StarterServiceOut,
)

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


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:100] or "custom"


def _starters(
    specialty_id: uuid.UUID, services: list[StarterServiceIn]
) -> list[SpecialtyStarterService]:
    return [SpecialtyStarterService(specialty_id=specialty_id, **s.model_dump()) for s in services]


def _name_conflict() -> AppError:
    return AppError(409, "name_taken", "That name is already in use.")


_NAME_INDEXES = ("uq_specialties_org_name", "uq_qualifications_org_name")


@asynccontextmanager
async def _name_unique(db: AsyncSession) -> AsyncIterator[None]:
    """Turn a lost race on the unique name index into the same 409 as the pre-check."""
    try:
        yield
        await db.flush()
    except IntegrityError as exc:
        if not any(index in str(exc.orig) for index in _NAME_INDEXES):
            raise
        await db.rollback()
        raise _name_conflict() from exc


_IN_USE_KEYS = (
    "fk_staff_specialty_id_specialties",
    "fk_staff_qualifications_qualification_id_qualifications",
)


async def _delete_unless_in_use(
    db: AsyncSession, repo: MasterRepository, row: Specialty | Qualification
) -> None:
    """Delete, turning a lost race against a doctor taking the row into the in-use 409."""
    try:
        await repo.delete_row(row)
        await db.commit()
    except IntegrityError as exc:
        if not any(key in str(exc.orig) for key in _IN_USE_KEYS):
            raise
        await db.rollback()
        raise AppError(409, "in_use", "A doctor still uses this.") from exc


async def _own_specialty(
    repo: MasterRepository, ctx: TenantContext, specialty_id: uuid.UUID
) -> Specialty:
    specialty = await repo.get_specialty(ctx.org_id, specialty_id)
    if specialty is None:
        raise AppError(404, "not_found", "Specialty not found.")
    if specialty.organization_id is None:
        raise AppError(403, "forbidden", "Shared specialties cannot be changed.")
    return specialty


async def _specialty_out(repo: MasterRepository, specialty: Specialty) -> SpecialtyOut:
    out = SpecialtyOut.model_validate(specialty)
    out.starter_services = [
        StarterServiceOut.model_validate(x) for x in await repo.starter_services_for([specialty.id])
    ]
    return out


@router.post("/specialties", status_code=status.HTTP_201_CREATED)
async def create_specialty(
    data: SpecialtyCreate,
    ctx: TenantContext = Depends(require_permission(Permission.MASTERS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> SpecialtyOut:
    repo = MasterRepository(db)
    if await repo.name_taken(Specialty, ctx.org_id, data.name):
        raise _name_conflict()
    specialty = Specialty(
        organization_id=ctx.org_id,
        slug=_slug(data.name),
        **data.model_dump(exclude={"starter_services"}),
    )
    async with _name_unique(db):
        await repo.add(specialty)
    await repo.replace_starter_services(
        specialty.id, _starters(specialty.id, data.starter_services)
    )
    await db.commit()
    return await _specialty_out(repo, specialty)


@router.patch("/specialties/{specialty_id}")
async def update_specialty(
    specialty_id: uuid.UUID,
    data: SpecialtyUpdate,
    ctx: TenantContext = Depends(require_permission(Permission.MASTERS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> SpecialtyOut:
    repo = MasterRepository(db)
    specialty = await _own_specialty(repo, ctx, specialty_id)
    changes = data.model_dump(exclude_unset=True, exclude={"starter_services"})
    changes = {k: v for k, v in changes.items() if v is not None or k == "wording_notes"}
    if "name" in changes and await repo.name_taken(
        Specialty, ctx.org_id, changes["name"], exclude_id=specialty.id
    ):
        raise _name_conflict()
    for field, value in changes.items():
        setattr(specialty, field, value)
    if "name" in changes:
        specialty.slug = _slug(changes["name"])
    async with _name_unique(db):
        pass
    if data.starter_services is not None:
        await repo.replace_starter_services(
            specialty.id, _starters(specialty.id, data.starter_services)
        )
    await db.commit()
    return await _specialty_out(repo, specialty)


@router.delete("/specialties/{specialty_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_specialty(
    specialty_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.MASTERS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> None:
    repo = MasterRepository(db)
    specialty = await _own_specialty(repo, ctx, specialty_id)
    if await repo.specialty_in_use(specialty.id):
        raise AppError(409, "in_use", "A doctor still uses this specialty.")
    await _delete_unless_in_use(db, repo, specialty)


@router.post("/qualifications", status_code=status.HTTP_201_CREATED)
async def create_qualification(
    data: QualificationCreate,
    ctx: TenantContext = Depends(require_permission(Permission.MASTERS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> QualificationOut:
    repo = MasterRepository(db)
    if await repo.name_taken(Qualification, ctx.org_id, data.name):
        raise _name_conflict()
    qualification = Qualification(organization_id=ctx.org_id, **data.model_dump())
    async with _name_unique(db):
        await repo.add(qualification)
    await db.commit()
    return QualificationOut.model_validate(qualification)


@router.delete("/qualifications/{qualification_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_qualification(
    qualification_id: uuid.UUID,
    ctx: TenantContext = Depends(require_permission(Permission.MASTERS_WRITE)),
    db: AsyncSession = Depends(get_session),
) -> None:
    repo = MasterRepository(db)
    qualification = await repo.get_qualification(ctx.org_id, qualification_id)
    if qualification is None:
        raise AppError(404, "not_found", "Qualification not found.")
    if qualification.organization_id is None:
        raise AppError(403, "forbidden", "Shared qualifications cannot be changed.")
    if await repo.qualification_in_use(qualification.id):
        raise AppError(409, "in_use", "A doctor still holds this qualification.")
    await _delete_unless_in_use(db, repo, qualification)
