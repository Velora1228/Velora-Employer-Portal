"""Company (tenant) onboarding endpoints (/api/v1/companies). super_admin only."""
import uuid

from fastapi import APIRouter, Depends

from App.Api.Deps import Caller, require
from App.Core.rbac import Permission
from App.Schemas.company import CompanyCreateRequest, CompanyRead
from App.Services import company_service

router = APIRouter(prefix="/companies", tags=["companies"])


@router.post("", response_model=CompanyRead, status_code=201)
def create_company(body: CompanyCreateRequest,
                   caller: Caller = Depends(require(Permission.COMPANY_MANAGE))):
    company = company_service.create_company(
        caller.db, caller.principal, body.model_dump(exclude_unset=True)
    )
    return CompanyRead.model_validate(company)


@router.get("/{company_id}", response_model=CompanyRead)
def get_company(company_id: uuid.UUID,
                caller: Caller = Depends(require(Permission.COMPANY_MANAGE))):
    return CompanyRead.model_validate(
        company_service.get_company(caller.db, caller.principal, company_id)
    )
