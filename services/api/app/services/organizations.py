import uuid
from datetime import timedelta

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.permissions import Role, may_assign
from app.core.security import hash_token, new_token
from app.integrations.messaging.email import EmailMessage, EmailSender
from app.models.organization import Invitation, Membership, Organization
from app.models.user import User
from app.repositories.organizations import (
    InvitationRepository,
    MembershipRepository,
    OrganizationRepository,
)
from app.repositories.users import UserRepository, utcnow
from app.schemas.organization import InvitationCreate, OrganizationUpdate

log = structlog.get_logger()


class OrganizationService:
    def __init__(self, db: AsyncSession, email: EmailSender) -> None:
        self.db = db
        self.email = email
        self.settings = get_settings()
        self.orgs = OrganizationRepository(db)
        self.memberships = MembershipRepository(db)
        self.invitations = InvitationRepository(db)
        self.users = UserRepository(db)

    async def update(self, org: Organization, data: OrganizationUpdate) -> Organization:
        for field, value in data.model_dump(exclude_unset=True).items():
            if value is not None:
                setattr(org, field, value)
        await self.db.commit()
        return org

    async def list_members(self, org_id: uuid.UUID) -> list[tuple[Membership, User]]:
        return await self.memberships.list_members(org_id)

    async def invite(
        self, org: Organization, inviter: User, inviter_role: Role, data: InvitationCreate
    ) -> Invitation:
        if inviter.email_verified_at is None:
            raise AppError(403, "email_not_verified", "Verify your email before inviting people.")
        if not may_assign(inviter_role, data.role):
            raise AppError(403, "forbidden", "You cannot invite someone with that role.")

        email = data.email.lower()
        existing = await self.users.get_by_email(email)
        if existing and await self.memberships.get(existing.id, org.id):
            raise AppError(409, "already_member", "This person is already on the team.")

        raw = new_token()
        invitation = await self.invitations.add(
            Invitation(
                organization_id=org.id,
                email=email,
                role=data.role,
                token_hash=hash_token(raw),
                invited_by=inviter.id,
                expires_at=utcnow() + timedelta(days=self.settings.invitation_ttl_days),
            )
        )
        await self.db.commit()
        try:
            await self.email.send(
                EmailMessage(
                    organization_id=org.id,
                    to=email,
                    subject=f"You're invited to {org.name}",
                    body=f"{inviter.full_name} invited you to join {org.name} "
                    f"as {data.role.value}.\n"
                    f"Accept: {self.settings.web_base_url}/accept-invitation?token={raw}",
                )
            )
        except Exception:
            log.exception("invitation_email_failed")
        return invitation

    async def accept_invitation(self, user: User, token: str) -> Membership:
        if user.email_verified_at is None:
            raise AppError(403, "email_not_verified", "Verify your email before accepting.")
        invitation = await self.invitations.consume(hash_token(token), user.email)
        if invitation is None:
            raise AppError(400, "invalid_token", "This invitation is invalid or has expired.")
        if await self.memberships.get(user.id, invitation.organization_id):
            raise AppError(409, "already_member", "You are already on this team.")
        membership = await self.memberships.add(
            Membership(
                user_id=user.id, organization_id=invitation.organization_id, role=invitation.role
            )
        )
        await self.db.commit()
        return membership
