import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Depends, Header, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.permissions import Permission, Role, has_permission
from app.core.security import hash_token
from app.db.session import get_session
from app.models.organization import Organization, OrganizationStatus
from app.models.user import User, UserStatus
from app.repositories.organizations import MembershipRepository, OrganizationRepository
from app.repositories.users import SessionRepository, UserRepository, utcnow
from app.services.access import AccessScope, build_scope


@dataclass(frozen=True)
class CurrentUser:
    user: User
    session_token: str


@dataclass(frozen=True)
class TenantContext:
    """The authenticated user acting inside exactly one organization."""

    user: User
    organization: Organization
    role: Role
    membership_id: uuid.UUID
    scope: AccessScope

    @property
    def org_id(self) -> uuid.UUID:
        return self.organization.id


async def get_current_user(
    request: Request, db: AsyncSession = Depends(get_session)
) -> CurrentUser:
    settings = get_settings()
    raw = request.cookies.get(settings.session_cookie_name)
    if not raw:
        raise AppError(401, "unauthorized", "Log in to continue.")

    sessions = SessionRepository(db)
    session = await sessions.get_active(hash_token(raw))
    if session is None:
        raise AppError(401, "unauthorized", "Your session has expired. Log in again.")
    user = await UserRepository(db).get(session.user_id)
    if user is None:
        raise AppError(401, "unauthorized", "Log in to continue.")
    if user.status != UserStatus.ACTIVE:
        raise AppError(403, "account_suspended", "This account is suspended.")

    now = utcnow()
    if now - session.last_used_at > timedelta(hours=1):  # sliding expiry, written at most hourly
        session.last_used_at = now
        session.expires_at = now + timedelta(days=settings.session_ttl_days)
        await db.commit()
    return CurrentUser(user=user, session_token=raw)


async def get_tenant_context(
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
    x_organization_id: uuid.UUID | None = Header(default=None),
) -> TenantContext:
    """Resolve the organization from the user's own memberships, never from a bare ID."""
    memberships = await MembershipRepository(db).for_user(current.user.id)
    if not memberships:
        raise AppError(403, "no_organization", "Create or join an organization first.")

    if x_organization_id is not None:
        match = next((m for m in memberships if m[0].organization_id == x_organization_id), None)
        if match is None:
            raise AppError(403, "forbidden", "You do not have access to this organization.")
    elif len(memberships) == 1:
        match = memberships[0]
    else:
        raise AppError(400, "organization_required", "Send the X-Organization-ID header.")

    membership, org = match
    org = await OrganizationRepository(db).get(org.id) or org
    if org.status != OrganizationStatus.ACTIVE:
        raise AppError(403, "organization_suspended", "This organization is suspended.")
    scope = await build_scope(db, org.id, membership, membership.role)
    return TenantContext(
        user=current.user,
        organization=org,
        role=membership.role,
        membership_id=membership.id,
        scope=scope,
    )


def require_permission(permission: Permission) -> Callable[..., Awaitable[TenantContext]]:
    async def dependency(ctx: TenantContext = Depends(get_tenant_context)) -> TenantContext:
        if not has_permission(ctx.role, permission):
            raise AppError(403, "forbidden", "You do not have permission to do this.")
        return ctx

    return dependency
