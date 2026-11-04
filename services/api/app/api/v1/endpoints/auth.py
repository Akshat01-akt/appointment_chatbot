from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.rate_limit import rate_limit
from app.db.session import get_session
from app.dependencies.auth import CurrentUser, get_current_user
from app.integrations.messaging.email import EmailSender, get_email_sender
from app.models.user import User
from app.repositories.organizations import MembershipRepository
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    MembershipOut,
    MeOut,
    RegisterRequest,
    ResetPasswordRequest,
    UserOut,
    VerifyEmailRequest,
)
from app.services.auth import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])
limited = Depends(rate_limit("auth"))


def _service(
    db: AsyncSession = Depends(get_session), email: EmailSender = Depends(get_email_sender)
) -> AuthService:
    return AuthService(db, email)


def _user_out(user: User) -> UserOut:
    return UserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        email_verified=user.email_verified_at is not None,
        is_platform_admin=user.is_platform_admin,
    )


def _set_cookie(response: Response, token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        max_age=settings.session_ttl_days * 86400,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
    )


@router.post("/register", status_code=status.HTTP_201_CREATED, dependencies=[limited])
async def register(
    data: RegisterRequest, response: Response, service: AuthService = Depends(_service)
) -> UserOut:
    user, token = await service.register(data)
    _set_cookie(response, token)
    return _user_out(user)


@router.post("/login", dependencies=[limited])
async def login(
    data: LoginRequest, response: Response, service: AuthService = Depends(_service)
) -> UserOut:
    user, token = await service.login(data.email, data.password)
    _set_cookie(response, token)
    return _user_out(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    response: Response,
    current: CurrentUser = Depends(get_current_user),
    service: AuthService = Depends(_service),
) -> None:
    await service.logout(current.session_token)
    response.delete_cookie(get_settings().session_cookie_name, path="/")


@router.get("/me")
async def me(
    request: Request,
    current: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_session),
) -> MeOut:
    rows = await MembershipRepository(db).for_user(current.user.id)
    return MeOut(
        user=_user_out(current.user),
        memberships=[
            MembershipOut(
                organization_id=o.id,
                organization_name=o.name,
                organization_slug=o.slug,
                role=m.role,
            )
            for m, o in rows
        ],
    )


@router.post("/verify-email", status_code=status.HTTP_204_NO_CONTENT, dependencies=[limited])
async def verify_email(data: VerifyEmailRequest, service: AuthService = Depends(_service)) -> None:
    await service.verify_email(data.email, data.code)


@router.post("/resend-verification", status_code=status.HTTP_204_NO_CONTENT, dependencies=[limited])
async def resend_verification(
    current: CurrentUser = Depends(get_current_user), service: AuthService = Depends(_service)
) -> None:
    await service.resend_verification(current.user)


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED, dependencies=[limited])
async def forgot_password(
    data: ForgotPasswordRequest, service: AuthService = Depends(_service)
) -> dict[str, str]:
    await service.forgot_password(data.email)
    return {"message": "If an account exists for that email, a reset code is on its way."}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT, dependencies=[limited])
async def reset_password(
    data: ResetPasswordRequest, service: AuthService = Depends(_service)
) -> None:
    await service.reset_password(data.email, data.code, data.new_password)
