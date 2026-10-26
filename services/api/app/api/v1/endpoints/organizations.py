from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import Permission
from app.db.session import get_session
from app.dependencies.auth import CurrentUser, TenantContext, get_current_user, require_permission
from app.integrations.messaging.email import EmailSender, get_email_sender
from app.schemas.organization import (
    InvitationAccept,
    InvitationCreate,
    InvitationOut,
    MemberOut,
    OrganizationOut,
    OrganizationUpdate,
)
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


@router.get("/organizations/me/members")
async def list_members(
    ctx: TenantContext = Depends(require_permission(Permission.MEMBERS_READ)),
    service: OrganizationService = Depends(_service),
) -> list[MemberOut]:
    rows = await service.list_members(ctx.org_id)
    return [
        MemberOut(user_id=u.id, email=u.email, full_name=u.full_name, role=m.role) for m, u in rows
    ]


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
