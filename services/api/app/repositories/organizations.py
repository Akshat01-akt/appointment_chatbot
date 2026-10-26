import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Invitation, Membership, Organization
from app.models.user import User


class OrganizationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(self, org: Organization) -> Organization:
        self.db.add(org)
        await self.db.flush()
        return org

    async def get(self, org_id: uuid.UUID) -> Organization | None:
        return await self.db.get(Organization, org_id)

    async def get_by_slug(self, slug: str) -> Organization | None:
        result = await self.db.execute(select(Organization).where(Organization.slug == slug))
        return result.scalar_one_or_none()

    async def slug_exists(self, slug: str) -> bool:
        result = await self.db.execute(select(Organization.id).where(Organization.slug == slug))
        return result.scalar_one_or_none() is not None


class MembershipRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(self, membership: Membership) -> Membership:
        self.db.add(membership)
        await self.db.flush()
        return membership

    async def for_user(self, user_id: uuid.UUID) -> list[tuple[Membership, Organization]]:
        result = await self.db.execute(
            select(Membership, Organization)
            .join(Organization, Organization.id == Membership.organization_id)
            .where(Membership.user_id == user_id)
            .order_by(Membership.created_at)
        )
        return [(m, o) for m, o in result.all()]

    async def get(self, user_id: uuid.UUID, org_id: uuid.UUID) -> Membership | None:
        result = await self.db.execute(
            select(Membership).where(
                Membership.user_id == user_id, Membership.organization_id == org_id
            )
        )
        return result.scalar_one_or_none()

    async def list_members(self, org_id: uuid.UUID) -> list[tuple[Membership, User]]:
        result = await self.db.execute(
            select(Membership, User)
            .join(User, User.id == Membership.user_id)
            .where(Membership.organization_id == org_id)
            .order_by(Membership.created_at)
        )
        return [(m, u) for m, u in result.all()]


class InvitationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(self, invitation: Invitation) -> Invitation:
        self.db.add(invitation)
        await self.db.flush()
        return invitation

    async def consume(self, token_hash: str, email: str) -> Invitation | None:
        """Atomically accept a valid pending invitation addressed to `email`."""
        now = datetime.now(UTC)
        result = await self.db.execute(
            update(Invitation)
            .where(
                Invitation.token_hash == token_hash,
                Invitation.email == email.lower(),
                Invitation.accepted_at.is_(None),
                Invitation.expires_at > now,
            )
            .values(accepted_at=now)
            .returning(Invitation)
        )
        return result.scalar_one_or_none()
