"""Company policy endpoints (/api/v1/policy).

``GET`` returns the active version (any policy reader). ``POST`` publishes a new
immutable version from a partial change (policy managers only)."""
from fastapi import APIRouter, Depends

from App.Api.Deps import Caller, require
from App.Core.rbac import Permission
from App.Schemas.policy import PolicyPublishRequest, PolicyRead
from App.Services import policy_service


router = APIRouter(prefix="/policy", tags=["policy"])


@router.get("", response_model=PolicyRead)
def get_active_policy(caller: Caller = Depends(require(Permission.POLICY_READ))):
    policy = policy_service.get_active_policy(caller.db, caller.principal)
    return PolicyRead(**policy_service.serialize_policy(policy))


@router.post("", response_model=PolicyRead, status_code=201)
def publish_policy(body: PolicyPublishRequest,
                   caller: Caller = Depends(require(Permission.POLICY_MANAGE))):
    policy = policy_service.publish_policy(
        caller.db, caller.principal, body.model_dump(exclude_unset=True)
    )
    return PolicyRead(**policy_service.serialize_policy(policy))
