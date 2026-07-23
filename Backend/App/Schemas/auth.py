"""Auth endpoint DTOs."""
import uuid
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class LoginResponse(BaseModel):
    """Login outcome. Exactly one branch is populated:
    * ``authenticated``          -> access_token/expires_in (refresh set as cookie)
    * ``mfa_required``           -> mfa_token
    * ``password_reset_required``-> reset_token
    """

    status: str
    access_token: Optional[str] = None
    token_type: Optional[str] = None
    expires_in: Optional[int] = None
    mfa_token: Optional[str] = None
    reset_token: Optional[str] = None


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class MfaVerifyRequest(BaseModel):
    mfa_token: str
    code: str = Field(min_length=1)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=1)


class ForcedResetRequest(BaseModel):
    reset_token: str
    new_password: str = Field(min_length=1)


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(min_length=1)


class MfaEnrollStartResponse(BaseModel):
    secret: str
    otpauth_uri: str


class MfaEnrollVerifyRequest(BaseModel):
    code: str = Field(min_length=1)


class MfaEnrollVerifyResponse(BaseModel):
    recovery_codes: List[str]


class MfaDisableRequest(BaseModel):
    password: str = Field(min_length=1)
    code: str = Field(min_length=1)


class MeResponse(BaseModel):
    id: uuid.UUID
    email: str
    role: str
    company_id: Optional[uuid.UUID]
    is_super_admin: bool
    mfa_enabled: bool
    permissions: List[str]
    # Employee self-service identity: populated only when the login is linked to
    # an employee record (role == employee). ``employee_external_id`` is the real
    # roster handle (e.g. "NW-0001") — the employee domain carries no personal
    # name, so this is the honest identity to surface, never a fabricated one.
    employee_id: Optional[uuid.UUID] = None
    employee_external_id: Optional[str] = None
