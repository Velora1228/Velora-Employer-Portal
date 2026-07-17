"""User-administration DTOs. Never exposes password_hash / mfa_secret."""
import datetime
import uuid
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr

from App.Core.enums import UserRole


class UserCreateRequest(BaseModel):
    email: EmailStr
    role: UserRole
    employee_id: Optional[uuid.UUID] = None
    # Only used by super_admin to target a tenant; ignored for company_admin
    # (their own company is enforced).
    company_id: Optional[uuid.UUID] = None


class UserUpdateRequest(BaseModel):
    role: Optional[UserRole] = None
    is_active: Optional[bool] = None


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    role: UserRole
    company_id: Optional[uuid.UUID]
    is_active: bool
    must_reset_password: bool
    mfa_enabled: bool
    created_at: datetime.datetime
