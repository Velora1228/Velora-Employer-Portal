"""User administration endpoints (/api/v1/users)."""
import uuid
from typing import List

from fastapi import APIRouter, Depends

from App.Api.Deps import Caller, require
from App.Core.rbac import Permission
from App.Core.roles import ROLE_DEFINITIONS, can_assign
from App.Schemas.common import MessageResponse
from App.Schemas.user import RoleInfo, UserCreateRequest, UserRead, UserUpdateRequest
from App.Services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.post("", response_model=UserRead, status_code=201)
def create_user(body: UserCreateRequest,
                caller: Caller = Depends(require(Permission.USER_MANAGE))):
    user = user_service.create_user(
        caller.db, caller.principal,
        email=body.email, role=body.role,
        employee_id=body.employee_id, company_id=body.company_id,
    )
    return UserRead.model_validate(user)


@router.get("", response_model=List[UserRead])
def list_users(caller: Caller = Depends(require(Permission.USER_READ))):
    return [UserRead.model_validate(u) for u in user_service.list_users(caller.db)]


# Declared before /{user_id} so the literal path wins over the UUID param.
@router.get("/roles", response_model=List[RoleInfo])
def list_roles(caller: Caller = Depends(require(Permission.USER_MANAGE))):
    """The role catalog for the current actor: every role (for display) with an
    actor-scoped `assignable` flag + reason, derived from the canonical registry."""
    actor = caller.principal.role
    out = []
    for role, d in ROLE_DEFINITIONS.items():
        assignable, restriction = can_assign(actor, role)
        out.append(RoleInfo(
            value=d.value, label=d.label, description=d.description,
            scope=d.scope.value, assignable=assignable, restriction=restriction,
        ))
    return out


@router.get("/{user_id}", response_model=UserRead)
def get_user(user_id: uuid.UUID, caller: Caller = Depends(require(Permission.USER_READ))):
    return UserRead.model_validate(user_service.get_user(caller.db, user_id))


@router.patch("/{user_id}", response_model=UserRead)
def update_user(user_id: uuid.UUID, body: UserUpdateRequest,
                caller: Caller = Depends(require(Permission.USER_MANAGE))):
    user = user_service.update_user(
        caller.db, caller.principal, user_id, role=body.role, is_active=body.is_active
    )
    return UserRead.model_validate(user)


@router.post("/{user_id}/reset-password", response_model=MessageResponse)
def reset_user_password(user_id: uuid.UUID,
                        caller: Caller = Depends(require(Permission.USER_MANAGE))):
    user_service.admin_reset_password(caller.db, caller.principal, user_id)
    return MessageResponse(message="password reset required on next login")


@router.post("/{user_id}/deactivate", response_model=MessageResponse)
def deactivate_user(user_id: uuid.UUID,
                    caller: Caller = Depends(require(Permission.USER_MANAGE))):
    user_service.deactivate_user(caller.db, caller.principal, user_id)
    return MessageResponse(message="user deactivated")
