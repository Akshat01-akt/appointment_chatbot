import hmac
import re
import secrets
import uuid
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
from app.integrations.messaging.email import EmailSender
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
from app.services.email_templates import build_message

log = structlog.get_logger()


def _code_hash(token_id: uuid.UUID, code: str) -> str:
    return hash_token(f"{token_id}:{code}")  # salted by the row id; tries are limited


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

    async def verify_email(self, email: str, code: str) -> None:
        user = await self._check_code(email, code, EmailTokenPurpose.VERIFY_EMAIL)
        if user.email_verified_at is None:
            user.email_verified_at = utcnow()
        await self.db.commit()

    async def resend_verification(self, user: User) -> None:
        if user.email_verified_at is None:
            await self._send_verification(user)
            await self.db.commit()

    async def forgot_password(self, email: str) -> None:
        """Always succeeds from the caller's view so accounts cannot be enumerated."""
        user = await self.users.get_by_email(email.lower())
        if user is None or user.status != UserStatus.ACTIVE:
            return
        code = await self._issue_code(user, EmailTokenPurpose.RESET_PASSWORD)
        await self.db.commit()
        await self._send_code(user, "forgot_password", {"otp_code": code})

    async def reset_password(self, email: str, code: str, new_password: str) -> None:
        user = await self._check_code(email, code, EmailTokenPurpose.RESET_PASSWORD)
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

    async def _issue_code(self, user: User, purpose: EmailTokenPurpose) -> str:
        await self.tokens.invalidate(user.id, purpose)
        token_id, code = uuid.uuid4(), f"{secrets.randbelow(10**6):06d}"
        await self.tokens.add(
            EmailToken(
                id=token_id,
                user_id=user.id,
                purpose=purpose,
                token_hash=_code_hash(token_id, code),
                expires_at=utcnow() + timedelta(minutes=self.settings.email_code_ttl_minutes),
            )
        )
        return code

    async def _check_code(self, email: str, code: str, purpose: EmailTokenPurpose) -> User:
        """The user the code belongs to; the code is used up. Wrong tries are counted."""
        wrong = AppError(400, "invalid_code", "That code is wrong or has expired.")
        user = await self.users.get_by_email(email.lower())
        row = await self.tokens.latest_active(user.id, purpose) if user else None
        if user is None or row is None:
            raise wrong
        if row.attempts >= self.settings.email_code_max_attempts:
            raise AppError(429, "too_many_attempts", "Too many wrong tries. Ask for a new code.")
        if not hmac.compare_digest(row.token_hash, _code_hash(row.id, code)):
            row.attempts += 1
            await self.db.commit()  # the failed try must be counted even though we reject
            raise wrong
        row.used_at = utcnow()
        return user

    async def _send_verification(self, user: User) -> None:
        code = await self._issue_code(user, EmailTokenPurpose.VERIFY_EMAIL)
        await self._send_code(user, "email_verification", {"verification_code": code})

    async def _send_code(self, user: User, kind: str, values: dict[str, str]) -> None:
        """Best effort: a mail failure must not fail the request (users can ask for a new code).
        The code itself is never logged."""
        try:
            rows = await self.memberships.for_user(user.id)
            org = rows[0][1] if rows else None
            message = await build_message(
                self.db,
                org,
                kind,
                user.email,
                {
                    "user_name": user.full_name,
                    "expiry_minutes": str(self.settings.email_code_ttl_minutes),
                    **values,
                },
            )
            await self.email.send(message)
        except Exception:
            log.exception("email_send_failed", template=kind)
