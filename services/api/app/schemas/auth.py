import uuid
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.core.permissions import Role
from app.core.security import MIN_PASSWORD_LENGTH
from app.schemas.common import SingleLine, validate_timezone

Password = Annotated[str, Field(min_length=MIN_PASSWORD_LENGTH, max_length=128)]
Timezone = Annotated[str, AfterValidator(validate_timezone)]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: Password
    full_name: Annotated[SingleLine, Field(min_length=1, max_length=200)]
    organization_name: Annotated[SingleLine, Field(min_length=2, max_length=200)] | None = None
    timezone: Timezone = "UTC"


class LoginRequest(BaseModel):
    email: EmailStr
    password: Annotated[str, Field(min_length=1, max_length=128)]


class TokenRequest(BaseModel):
    token: Annotated[str, Field(min_length=10, max_length=200)]


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


Code = Annotated[str, Field(pattern=r"^\d{6}$")]


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    code: Code


class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: Code
    new_password: Password


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    full_name: str
    email_verified: bool
    is_platform_admin: bool


class MembershipOut(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    organization_slug: str
    role: Role


class MeOut(BaseModel):
    user: UserOut
    memberships: list[MembershipOut]
