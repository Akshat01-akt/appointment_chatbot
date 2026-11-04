import re
from typing import Annotated, Any

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.common import SingleLine

_FIELDS = (
    "clinic_name",
    "logo_url",
    "sender_name",
    "support_email",
    "clinic_phone",
    "clinic_address",
    "clinic_website",
    "primary_color",
)
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_UNSAFE = re.compile(r"[\s\"'<>\\]")


class BrandingIn(BaseModel):
    """Every field is optional. A blank value clears the field."""

    clinic_name: Annotated[SingleLine, Field(max_length=200)] | None = None
    logo_url: Annotated[str, Field(max_length=500)] | None = None
    sender_name: Annotated[SingleLine, Field(max_length=100)] | None = None
    support_email: EmailStr | None = None
    clinic_phone: Annotated[SingleLine, Field(max_length=40)] | None = None
    clinic_address: Annotated[SingleLine, Field(max_length=300)] | None = None
    clinic_website: Annotated[str, Field(max_length=300)] | None = None
    primary_color: Annotated[str, Field(max_length=7)] | None = None

    @field_validator(*_FIELDS, mode="before")
    @classmethod
    def _blank_is_unset(cls, value: Any) -> Any:
        if isinstance(value, str) and not value.strip():
            return None
        return value.strip() if isinstance(value, str) else value

    @field_validator("logo_url")
    @classmethod
    def _logo(cls, value: str | None) -> str | None:
        if value is not None and not (value.startswith("https://") and not _UNSAFE.search(value)):
            raise ValueError("must be a secure (https) web address")
        return value

    @field_validator("clinic_website")
    @classmethod
    def _website(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if _UNSAFE.search(value):
            raise ValueError("must be a web address")
        if _SCHEME.match(value) and not value.lower().startswith(("http://", "https://")):
            raise ValueError("must start with http:// or https://")
        return value if _SCHEME.match(value) else f"https://{value}"

    @field_validator("primary_color")
    @classmethod
    def _color(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise ValueError("must look like #1a73e8")
        return value


class BrandingOut(BaseModel):
    clinic_name: str
    logo_url: str | None
    sender_name: str | None
    support_email: str | None
    clinic_phone: str | None
    clinic_address: str | None
    clinic_website: str | None
    primary_color: str | None


class TemplateIn(BaseModel):
    subject: str
    body: str


class TemplateOut(BaseModel):
    type: str
    name: str
    subject: str
    body: str
    is_custom: bool
    variables: list[str]
    required: list[str]


class EmailSettingsOut(BaseModel):
    branding: BrandingOut
    templates: list[TemplateOut]


class PreviewOut(BaseModel):
    subject: str
    text: str
    html: str


class TestResult(BaseModel):
    ok: bool
    sent_to: str
    error: str | None = None
