from datetime import datetime
from typing import Annotated, Literal, Self

from pydantic import BaseModel, EmailStr, Field, SecretStr, model_validator

from app.schemas.common import SingleLine

Provider = Literal["gmail", "outlook", "custom"]
Host = Annotated[
    str, Field(min_length=3, max_length=255, pattern=r"^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$")
]


class MailSettingsIn(BaseModel):
    provider: Provider
    username: Annotated[SingleLine, Field(min_length=1, max_length=320)]
    # Omitted on an update means "keep the saved password".
    password: Annotated[SecretStr, Field(min_length=1, max_length=200)] | None = None
    from_email: EmailStr | None = None
    from_name: Annotated[SingleLine, Field(max_length=100)] | None = None
    # Only for "custom"; the presets fix the server.
    smtp_host: Host | None = None
    smtp_port: int | None = Field(default=None, ge=1, le=65535)
    smtp_security: Literal["starttls", "ssl"] | None = None

    @model_validator(mode="after")
    def _complete(self) -> Self:
        if self.provider == "custom":
            if not (self.smtp_host and self.smtp_port and self.smtp_security):
                raise ValueError("Enter the mail server, port and security for a custom account.")
            if not self.from_email:
                raise ValueError("Enter the address emails are sent from.")
        elif "@" not in self.username:
            raise ValueError("Enter your full email address.")
        return self


class MailSettingsOut(BaseModel):
    provider: Provider
    username: str
    from_email: str
    from_name: str | None
    smtp_host: str
    smtp_port: int
    smtp_security: str
    has_password: bool = True
    status: Literal["ok", "failed"] | None
    last_error: str | None
    last_checked_at: datetime | None


class MailTestResult(BaseModel):
    ok: bool
    sent_to: str
    error: str | None = None
