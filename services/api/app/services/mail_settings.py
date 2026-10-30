from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError
from app.core.secrets import encrypt
from app.integrations.messaging.email import EmailMessage
from app.integrations.messaging.org_mail import PRESETS, check_target, send_with
from app.models.organization import Organization, OrganizationMailSettings
from app.schemas.mail_settings import MailSettingsIn, MailSettingsOut, MailTestResult


def to_out(row: OrganizationMailSettings) -> MailSettingsOut:
    return MailSettingsOut(
        provider=row.provider,
        username=row.username,
        from_email=row.from_email,
        from_name=row.from_name,
        smtp_host=row.smtp_host,
        smtp_port=row.smtp_port,
        smtp_security=row.smtp_security,
        status=row.last_status,
        last_error=row.last_error,
        last_checked_at=row.last_checked_at,
    )


class MailSettingsService:
    def __init__(self, db: AsyncSession, org: Organization) -> None:
        self.db = db
        self.org = org

    async def get(self) -> OrganizationMailSettings | None:
        return (
            await self.db.execute(
                select(OrganizationMailSettings).where(
                    OrganizationMailSettings.organization_id == self.org.id
                )
            )
        ).scalar_one_or_none()

    async def save(self, data: MailSettingsIn) -> OrganizationMailSettings:
        row = await self.get()
        if data.provider == "custom":
            if not (data.smtp_host and data.smtp_port and data.smtp_security):
                raise AppError(422, "validation_error", "Enter the mail server, port and security.")
            host, port, security = data.smtp_host.lower(), data.smtp_port, data.smtp_security
        else:
            host, port, security = PRESETS[data.provider]
        await check_target(host, port)
        values = {
            "provider": data.provider,
            "smtp_host": host,
            "smtp_port": port,
            "smtp_security": security,
            "username": data.username,
            "from_email": str(data.from_email or data.username).lower(),
            "from_name": data.from_name or None,
            "is_enabled": True,
            # A changed setup has not been proven yet.
            "last_status": None,
            "last_error": None,
            "last_checked_at": None,
        }
        if row is None:
            if data.password is None:
                raise AppError(422, "validation_error", "Enter the email password.")
            row = OrganizationMailSettings(
                organization_id=self.org.id,
                password_encrypted=encrypt(data.password.get_secret_value()),
                **values,
            )
            self.db.add(row)
        else:
            for key, value in values.items():
                setattr(row, key, value)
            if data.password is not None:
                row.password_encrypted = encrypt(data.password.get_secret_value())
        await self.db.commit()
        return row

    async def remove(self) -> None:
        row = await self.get()
        if row is not None:
            await self.db.delete(row)
            await self.db.commit()

    async def send_test(self, to: str) -> MailTestResult:
        row = await self.get()
        if row is None:
            raise AppError(404, "not_found", "Set up your mail account first.")
        message = EmailMessage(
            to=to,
            subject=f"Test email from {self.org.name}",
            body=(
                f"This is a test from {self.org.name}.\n\n"
                "If you can read it, patient confirmations and reminders will be sent from "
                f"{row.from_email}."
            ),
        )
        try:
            await send_with(self.db, row, message)
        except Exception:  # noqa: BLE001 - the reason is stored on the row, in safe words
            return MailTestResult(ok=False, sent_to=to, error=row.last_error)
        return MailTestResult(ok=True, sent_to=to)
