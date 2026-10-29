import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import CurrentUser, TenantContext, get_current_user, require_permission
from app.integrations.messaging.email import EmailSender, get_email_sender
from app.schemas.organization import (
    AccessUpdate,
    InvitationAccept,
    InvitationCreate,
    InvitationOut,
    MemberOut,
    OrganizationOut,
    OrganizationUpdate,
    RoleChange,
)
from app.services.member_access import MemberAccessService
from app.services.organizations import OrganizationService

router = APIRouter(tags=["organizations"])


def _service(
    db: AsyncSession = Depends(get_session), email: EmailSender = Depends(get_email_sender)
) -> OrganizationService:
    return OrganizationService(db, email)


@router.get("/organizations/me")
async def get_my_organization(
    ctx: TenantContext = Depends(require_permission(Permission.ORGANIZATION_READ)),
) -> OrganizationOut:
    return OrganizationOut.model_validate(ctx.organization)


@router.patch("/organizations/me")
async def update_my_organization(
    data: OrganizationUpdate,
    ctx: TenantContext = Depends(require_permission(Permission.ORGANIZATION_WRITE)),
    service: OrganizationService = Depends(_service),
) -> OrganizationOut:
    return OrganizationOut.model_validate(await service.update(ctx.organization, data))


def _access(ctx: TenantContext, db: AsyncSession) -> MemberAccessService:
    return MemberAccessService(db, ctx.org_id, ctx.role, ctx.membership_id, ctx.scope)


@router.get("/organizations/me/members")
async def list_members(
    ctx: TenantContext = Depends(require_permission(Permission.MEMBERS_READ)),
    db: AsyncSession = Depends(get_session),
) -> list[MemberOut]:
    return await _access(ctx, db).list_members()


@router.put("/organizations/me/members/{user_id}/role")
async def change_member_role(
    user_id: uuid.UUID,
    data: RoleChange,
    ctx: TenantContext = Depends(require_permission(Permission.ACCESS_MANAGE)),
    db: AsyncSession = Depends(get_session),
) -> MemberOut:
    return await _access(ctx, db).change_role(user_id, data.role)


@router.put("/organizations/me/members/{user_id}/access")
async def update_member_access(
    user_id: uuid.UUID,
    data: AccessUpdate,
    ctx: TenantContext = Depends(require_permission(Permission.ACCESS_MANAGE)),
    db: AsyncSession = Depends(get_session),
) -> MemberOut:
    return await _access(ctx, db).update_access(user_id, data)


@router.post("/organizations/me/invitations", status_code=status.HTTP_201_CREATED)
async def invite_member(
    data: InvitationCreate,
    ctx: TenantContext = Depends(require_permission(Permission.MEMBERS_INVITE)),
    service: OrganizationService = Depends(_service),
) -> InvitationOut:
    invitation = await service.invite(ctx.organization, ctx.user, ctx.role, data)
    return InvitationOut(id=invitation.id, email=invitation.email, role=invitation.role)


@router.post("/invitations/accept", status_code=status.HTTP_204_NO_CONTENT)
async def accept_invitation(
    data: InvitationAccept,
    current: CurrentUser = Depends(get_current_user),
    service: OrganizationService = Depends(_service),
) -> None:
    await service.accept_invitation(current.user, data.token)
