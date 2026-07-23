"""Authentication & account endpoints (/api/v1/auth)."""
from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import select

from App.Api.Deps import Caller, get_refresh_cookie, require
from App.Core.config import settings
from App.Db.models import Employee, User
from App.Schemas.auth import (
    ChangePasswordRequest,
    ForcedResetRequest,
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    MeResponse,
    MfaDisableRequest,
    MfaEnrollStartResponse,
    MfaEnrollVerifyRequest,
    MfaEnrollVerifyResponse,
    MfaVerifyRequest,
    ResetPasswordRequest,
    TokenResponse,
)
from App.Schemas.common import MessageResponse
from App.Services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _client(request: Request):
    ua = request.headers.get("User-Agent")
    ip = request.client.host if request.client else None
    return ua, ip


def _set_refresh_cookie(response: Response, raw: str) -> None:
    response.set_cookie(
        key=settings.refresh_cookie_name,
        value=raw,
        max_age=settings.refresh_token_ttl,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite=settings.refresh_cookie_samesite,
        path=settings.refresh_cookie_path,
        domain=settings.refresh_cookie_domain,
    )


def _clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.refresh_cookie_name,
        path=settings.refresh_cookie_path,
        domain=settings.refresh_cookie_domain,
    )


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request, response: Response):
    ua, ip = _client(request)
    result = auth_service.login(body.email, body.password, user_agent=ua, ip=ip)
    if result.status == auth_service.AUTHENTICATED:
        _set_refresh_cookie(response, result.tokens.refresh_token)
        return LoginResponse(
            status=result.status,
            access_token=result.tokens.access_token,
            token_type="bearer",
            expires_in=result.tokens.access_expires_in,
        )
    if result.status == auth_service.MFA_REQUIRED:
        return LoginResponse(status=result.status, mfa_token=result.challenge_token)
    return LoginResponse(status=result.status, reset_token=result.challenge_token)


@router.post("/mfa/verify", response_model=TokenResponse)
def mfa_verify(body: MfaVerifyRequest, request: Request, response: Response):
    ua, ip = _client(request)
    pair = auth_service.verify_mfa(body.mfa_token, body.code, user_agent=ua, ip=ip)
    _set_refresh_cookie(response, pair.refresh_token)
    return TokenResponse(access_token=pair.access_token, expires_in=pair.access_expires_in)


@router.post("/refresh", response_model=TokenResponse)
def refresh(request: Request, response: Response, raw: str = Depends(get_refresh_cookie)):
    from App.Core.errors import InvalidToken

    if not raw:
        raise InvalidToken("no refresh token")
    ua, ip = _client(request)
    pair = auth_service.refresh(raw, user_agent=ua, ip=ip)
    _set_refresh_cookie(response, pair.refresh_token)
    return TokenResponse(access_token=pair.access_token, expires_in=pair.access_expires_in)


@router.post("/logout", response_model=MessageResponse)
def logout(response: Response, caller: Caller = Depends(require()),
           raw: str = Depends(get_refresh_cookie)):
    auth_service.logout(raw)
    _clear_refresh_cookie(response)
    return MessageResponse(message="logged out")


@router.post("/logout-all", response_model=MessageResponse)
def logout_all(response: Response, caller: Caller = Depends(require())):
    auth_service.logout_all(caller.db, caller.principal)
    _clear_refresh_cookie(response)
    return MessageResponse(message="all sessions revoked")


@router.post("/password/change", response_model=MessageResponse)
def change_password(body: ChangePasswordRequest, caller: Caller = Depends(require())):
    auth_service.change_password(
        caller.db, caller.principal, body.current_password, body.new_password
    )
    return MessageResponse(message="password changed")


@router.post("/password/forced-reset", response_model=TokenResponse)
def forced_reset(body: ForcedResetRequest, request: Request, response: Response):
    """Complete a forced first-login reset (reset-token authorized) -> tokens."""
    ua, ip = _client(request)
    pair = auth_service.complete_forced_reset(
        body.reset_token, body.new_password, user_agent=ua, ip=ip
    )
    _set_refresh_cookie(response, pair.refresh_token)
    return TokenResponse(access_token=pair.access_token, expires_in=pair.access_expires_in)


@router.post("/password/forgot", response_model=MessageResponse)
def forgot_password(body: ForgotPasswordRequest):
    # Always 200 — never reveal whether the email exists.
    auth_service.forgot_password(body.email)
    return MessageResponse(message="if the account exists, a reset link has been sent")


@router.post("/password/reset", response_model=MessageResponse)
def reset_password(body: ResetPasswordRequest):
    auth_service.reset_password(body.token, body.new_password)
    return MessageResponse(message="password reset")


@router.post("/mfa/enroll/start", response_model=MfaEnrollStartResponse)
def mfa_enroll_start(caller: Caller = Depends(require())):
    enrollment = auth_service.mfa_enroll_start(caller.db, caller.principal)
    return MfaEnrollStartResponse(secret=enrollment.secret, otpauth_uri=enrollment.otpauth_uri)


@router.post("/mfa/enroll/verify", response_model=MfaEnrollVerifyResponse)
def mfa_enroll_verify(body: MfaEnrollVerifyRequest, caller: Caller = Depends(require())):
    codes = auth_service.mfa_enroll_verify(caller.db, caller.principal, body.code)
    return MfaEnrollVerifyResponse(recovery_codes=codes)


@router.post("/mfa/disable", response_model=MessageResponse)
def mfa_disable(body: MfaDisableRequest, caller: Caller = Depends(require())):
    auth_service.mfa_disable(caller.db, caller.principal, body.password, body.code)
    return MessageResponse(message="mfa disabled")


@router.get("/me", response_model=MeResponse)
def me(caller: Caller = Depends(require())):
    user = caller.db.execute(
        select(User).where(User.id == caller.principal.user_id)
    ).scalar_one()
    # Resolve the roster handle when this login is linked to an employee. The
    # employee row is in the caller's own tenant, so this read passes RLS (the
    # tenant GUC is already set on this session). Missing/unlinked -> None.
    employee_external_id = None
    if user.employee_id is not None:
        employee_external_id = caller.db.execute(
            select(Employee.employee_external_id).where(Employee.id == user.employee_id)
        ).scalar_one_or_none()
    return MeResponse(
        id=user.id,
        email=user.email,
        role=user.role.value,
        company_id=user.company_id,
        is_super_admin=caller.principal.is_super_admin,
        mfa_enabled=user.mfa_enabled,
        permissions=sorted(caller.principal.perms),
        employee_id=user.employee_id,
        employee_external_id=employee_external_id,
    )
