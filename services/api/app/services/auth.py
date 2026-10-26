import re
import secrets
from datetime import timedelta

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.permissions import Role
from app.core.rate_limit import clear_login_failures, login_is_locked, record_login_failure
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    hash_token,
    new_token,
    verify_password,
)
from app.integrations.messaging.email import EmailMessage, EmailSender
from app.models.location import Location
from app.models.organization import Membership, Organization
from app.models.user import EmailToken, EmailTokenPurpose, Session, User, UserStatus
from app.repositories.locations import LocationRepository
from app.repositories.organizations import MembershipRepository, OrganizationRepository
from app.repositories.users import (
    EmailTokenRepository,
    SessionRepository,
    UserRepository,
    utcnow,
)
from app.schemas.auth import RegisterRequest

log = structlog.get_logger()


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:60] or "org"


class AuthService:
    def __init__(self, db: AsyncSession, email: EmailSender) -> None:
        self.db = db
        self.email = email
        self.settings = get_settings()
        self.users = UserRepository(db)
        self.sessions = SessionRepository(db)
        self.tokens = EmailTokenRepository(db)
        self.orgs = OrganizationRepository(db)
        self.memberships = MembershipRepository(db)

    async def register(self, data: RegisterRequest) -> tuple[User, str]:
        email = data.email.lower()
        if await self.users.get_by_email(email):
            raise AppError(409, "email_taken", "An account with this email already exists.")

        user = await self.users.add(
            User(email=email, full_name=data.full_name, password_hash=hash_password(data.password))
        )
        if data.organization_name:
            org = await self.orgs.add(
                Organization(
                    name=data.organization_name,
                    slug=await self._unique_slug(data.organization_name),
                    timezone=data.timezone,
                )
            )
            await self.memberships.add(
                Membership(user_id=user.id, organization_id=org.id, role=Role.OWNER)
            )
            await LocationRepository(self.db).add(
                Location(organization_id=org.id, name="Main", timezone=org.timezone)
            )

        await self._send_verification(user)
        raw_session = await self._create_session(user)
        await self.db.commit()
        return user, raw_session

    async def login(self, email: str, password: str) -> tuple[User, str]:
        if await login_is_locked(email):
            raise AppError(
                429,
                "too_many_attempts",
                "Too many failed attempts. Try again in 15 minutes, or reset your password.",
            )
        user = await self.users.get_by_email(email)
        # Always verify a hash so timing does not reveal whether the account exists.
        valid = verify_password(user.password_hash if user else DUMMY_PASSWORD_HASH, password)
        if user is None or not valid:
            await record_login_failure(email)  # counted even for unknown emails: no oracle
            raise AppError(401, "invalid_credentials", "Email or password is incorrect.")
        if user.status != UserStatus.ACTIVE:
            raise AppError(403, "account_suspended", "This account is suspended.")
        raw_session = await self._create_session(user)
        await self.db.commit()
        await clear_login_failures(email)
        return user, raw_session

    async def logout(self, raw_session: str) -> None:
        await self.sessions.revoke(hash_token(raw_session))
        await self.db.commit()

    async def verify_email(self, token: str) -> None:
        record = await self.tokens.consume(hash_token(token), EmailTokenPurpose.VERIFY_EMAIL)
        if record is None:
            raise AppError(400, "invalid_token", "This link is invalid or has expired.")
        user = await self.users.get(record.user_id)
        if user is not None and user.email_verified_at is None:
            user.email_verified_at = utcnow()
        await self.db.commit()

    async def resend_verification(self, user: User) -> None:
        if user.email_verified_at is None:
            await self._send_verification(user)
            await self.db.commit()

    async def forgot_password(self, email: str) -> None:
        """Always succeeds from the caller's view so accounts cannot be enumerated."""
        user = await self.users.get_by_email(email)
        if user is None or user.status != UserStatus.ACTIVE:
            return
        raw = await self._issue_token(
            user,
            EmailTokenPurpose.RESET_PASSWORD,
            timedelta(minutes=self.settings.password_reset_ttl_minutes),
        )
        await self.db.commit()
        await self._send(
            user.email,
            "Reset your password",
            f"Reset your password: {self.settings.web_base_url}/reset-password?token={raw}\n\n"
            "If you did not ask for this, ignore this email.",
        )

    async def reset_password(self, token: str, new_password: str) -> None:
        record = await self.tokens.consume(hash_token(token), EmailTokenPurpose.RESET_PASSWORD)
        if record is None:
            raise AppError(400, "invalid_token", "This link is invalid or has expired.")
        user = await self.users.get(record.user_id)
        if user is not None:
            user.password_hash = hash_password(new_password)
            await self.sessions.revoke_all_for_user(user.id)
            await clear_login_failures(user.email)  # the owner proved they hold the inbox
        await self.db.commit()

    async def _unique_slug(self, name: str) -> str:
        base = _slugify(name)
        slug = base
        while await self.orgs.slug_exists(slug):
            slug = f"{base}-{secrets.token_hex(3)}"
        return slug

    async def _create_session(self, user: User) -> str:
        raw = new_token()
        now = utcnow()
        await self.sessions.add(
            Session(
                user_id=user.id,
                token_hash=hash_token(raw),
                last_used_at=now,
                expires_at=now + timedelta(days=self.settings.session_ttl_days),
            )
        )
        return raw

    async def _issue_token(self, user: User, purpose: EmailTokenPurpose, ttl: timedelta) -> str:
        raw = new_token()
        await self.tokens.add(
            EmailToken(
                user_id=user.id,
                purpose=purpose,
                token_hash=hash_token(raw),
                expires_at=utcnow() + ttl,
            )
        )
        return raw

    async def _send_verification(self, user: User) -> None:
        raw = await self._issue_token(
            user,
            EmailTokenPurpose.VERIFY_EMAIL,
            timedelta(hours=self.settings.email_token_ttl_hours),
        )
        await self._send(
            user.email,
            "Verify your email",
            f"Verify your email: {self.settings.web_base_url}/verify-email?token={raw}",
        )

    async def _send(self, to: str, subject: str, body: str) -> None:
        """Best effort: a mail failure must not fail the request (users can resend)."""
        try:
            await self.email.send(EmailMessage(to=to, subject=subject, body=body))
        except Exception:
            log.exception("email_send_failed", subject=subject)
