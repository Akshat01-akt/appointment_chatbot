import uuid
from datetime import UTC, datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import EmailToken, EmailTokenPurpose, Session, User


def utcnow() -> datetime:
    return datetime.now(UTC)


class UserRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get(self, user_id: uuid.UUID) -> User | None:
        return await self.db.get(User, user_id)

    async def get_by_email(self, email: str) -> User | None:
        result = await self.db.execute(select(User).where(User.email == email.lower()))
        return result.scalar_one_or_none()

    async def add(self, user: User) -> User:
        self.db.add(user)
        await self.db.flush()
        return user


class SessionRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(self, session: Session) -> Session:
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_active(self, token_hash: str) -> Session | None:
        result = await self.db.execute(
            select(Session).where(
                Session.token_hash == token_hash,
                Session.revoked_at.is_(None),
                Session.expires_at > utcnow(),
            )
        )
        return result.scalar_one_or_none()

    async def revoke(self, token_hash: str) -> None:
        await self.db.execute(
            update(Session)
            .where(Session.token_hash == token_hash, Session.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )

    async def revoke_all_for_user(self, user_id: uuid.UUID) -> None:
        await self.db.execute(
            update(Session)
            .where(Session.user_id == user_id, Session.revoked_at.is_(None))
            .values(revoked_at=utcnow())
        )


class EmailTokenRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def add(self, token: EmailToken) -> None:
        self.db.add(token)
        await self.db.flush()

    async def consume(self, token_hash: str, purpose: EmailTokenPurpose) -> EmailToken | None:
        """Atomically mark a valid, unused token as used. Returns None if invalid or reused."""
        result = await self.db.execute(
            update(EmailToken)
            .where(
                EmailToken.token_hash == token_hash,
                EmailToken.purpose == purpose,
                EmailToken.used_at.is_(None),
                EmailToken.expires_at > utcnow(),
            )
            .values(used_at=utcnow())
            .returning(EmailToken)
        )
        return result.scalar_one_or_none()

    async def invalidate(self, user_id: uuid.UUID, purpose: EmailTokenPurpose) -> None:
        """A new code replaces any earlier unused one of the same kind."""
        await self.db.execute(
            update(EmailToken)
            .where(
                EmailToken.user_id == user_id,
                EmailToken.purpose == purpose,
                EmailToken.used_at.is_(None),
            )
            .values(used_at=utcnow())
        )

    async def latest_active(
        self, user_id: uuid.UUID, purpose: EmailTokenPurpose
    ) -> EmailToken | None:
        return (
            await self.db.execute(
                select(EmailToken)
                .where(
                    EmailToken.user_id == user_id,
                    EmailToken.purpose == purpose,
                    EmailToken.used_at.is_(None),
                    EmailToken.expires_at > utcnow(),
                )
                .order_by(EmailToken.created_at.desc())
                .limit(1)
                .with_for_update()
            )
        ).scalar_one_or_none()
