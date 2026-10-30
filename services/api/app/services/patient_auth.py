"""Patient sign-in: a one-time code emailed to a patient of one clinic, then a hashed session."""

import hmac
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.security import hash_token, new_token
from app.integrations.messaging.email import EmailMessage, EmailSender
from app.models.booking import Customer
from app.models.organization import Organization
from app.models.patient import PatientOtp, PatientSession


def patient_cookie_name(slug: str) -> str:
    return f"patient_{slug}"


def _code_hash(otp_id: uuid.UUID, code: str) -> str:
    return hash_token(f"{otp_id}:{code}")  # salted by the row id; tries are limited


class PatientAuthService:
    def __init__(
        self, db: AsyncSession, org: Organization, settings: Settings, sender: EmailSender
    ) -> None:
        self.db = db
        self.org = org
        self.settings = settings
        self.sender = sender

    async def request_code(self, email: str) -> None:
        now = datetime.now(UTC)
        latest = (
            await self.db.execute(
                select(PatientOtp.created_at)
                .where(
                    PatientOtp.organization_id == self.org.id,
                    PatientOtp.email == email,
                    PatientOtp.consumed_at.is_(None),  # a used code does not count
                )
                .order_by(PatientOtp.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if latest and latest > now - timedelta(seconds=self.settings.patient_otp_resend_seconds):
            raise AppError(
                429,
                "code_recently_sent",
                "A code was just sent. Wait a minute before asking again.",
            )
        code = f"{secrets.randbelow(10**6):06d}"
        otp_id = uuid.uuid4()
        self.db.add(
            PatientOtp(
                id=otp_id,
                organization_id=self.org.id,
                email=email,
                code_hash=_code_hash(otp_id, code),
                expires_at=now + timedelta(minutes=self.settings.patient_otp_ttl_minutes),
            )
        )
        await self.db.commit()
        await self.sender.send(
            EmailMessage(
                organization_id=self.org.id,
                to=email,
                subject=f"Your sign-in code for {self.org.name}",
                body=(
                    f"Your sign-in code is {code}.\n\n"
                    f"It works for {self.settings.patient_otp_ttl_minutes} minutes and only once. "
                    "If you did not ask for it, ignore this email."
                ),
            )
        )

    async def verify(self, email: str, code: str) -> str:
        now = datetime.now(UTC)
        otp = (
            await self.db.execute(
                select(PatientOtp)
                .where(
                    PatientOtp.organization_id == self.org.id,
                    PatientOtp.email == email,
                    PatientOtp.consumed_at.is_(None),
                    PatientOtp.expires_at > now,
                )
                .order_by(PatientOtp.created_at.desc())
                .limit(1)
                .with_for_update()
            )
        ).scalar_one_or_none()
        if otp is None:
            raise AppError(400, "invalid_code", "That code is wrong or has expired.")
        if otp.attempts >= self.settings.patient_otp_max_attempts:
            raise AppError(429, "too_many_attempts", "Too many wrong tries. Ask for a new code.")
        if not hmac.compare_digest(otp.code_hash, _code_hash(otp.id, code)):
            otp.attempts += 1
            await self.db.commit()  # the failed try must be counted even though we reject
            raise AppError(400, "invalid_code", "That code is wrong or has expired.")
        otp.consumed_at = now
        token = new_token()
        self.db.add(
            PatientSession(
                organization_id=self.org.id,
                email=email,
                token_hash=hash_token(token),
                expires_at=now + timedelta(days=self.settings.patient_session_days),
            )
        )
        await self.db.commit()
        return token

    async def session_email(self, token: str | None) -> str | None:
        if not token:
            return None
        found = (
            await self.db.execute(
                select(PatientSession.email).where(
                    PatientSession.organization_id == self.org.id,
                    PatientSession.token_hash == hash_token(token),
                    PatientSession.expires_at > datetime.now(UTC),
                )
            )
        ).scalar_one_or_none()
        return found

    async def end_session(self, token: str | None) -> None:
        if token:
            await self.db.execute(
                delete(PatientSession).where(
                    PatientSession.organization_id == self.org.id,
                    PatientSession.token_hash == hash_token(token),
                )
            )
            await self.db.commit()

    async def display_name(self, email: str) -> str | None:
        return (
            await self.db.execute(
                select(Customer.name)
                .where(Customer.organization_id == self.org.id, Customer.email == email)
                .order_by(Customer.created_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
