"""Company (tenant) onboarding.

Creating a company is a platform (super_admin) operation and is the *only* place
tenants are minted. It atomically provisions the tenant's default policy (v1) so
the recommendation engine has a policy to reference the moment employees exist —
without this, ``recommendations.policy_rules_id`` (a RESTRICT FK) has nothing to
point at. super_admin's session bypasses RLS, so the write to the new tenant's
``policy_rules`` is permitted by the ``tenant_isolation`` policy's super clause.
"""
import uuid
from typing import Any, Dict, List

from sqlalchemy import select
from sqlalchemy.orm import Session

from App.Core.context import Principal
from App.Core.enums import AuditAction
from App.Core.errors import NotFoundError, PermissionDenied, ValidationError
from App.Db.models import Company
from App.Services import audit_service, policy_service


def create_company(db: Session, principal: Principal, raw: Dict[str, Any]) -> Company:
    """Mint a tenant and provision its default policy. super_admin only."""
    # Defense-in-depth: the route already gates on COMPANY_MANAGE (super-only),
    # but tenant creation is sensitive enough to re-assert here.
    if not principal.is_super_admin:
        raise PermissionDenied("only super_admin may create companies")

    name = (raw.get("name") or "").strip()
    if not name:
        raise ValidationError("company name is required", details={"fields": {"name": "required"}})

    company = Company(
        name=name,
        industry=raw.get("industry"),
        size_band=raw.get("size_band"),
        payroll_cycle=raw.get("payroll_cycle"),
        employer_financial_health_flag=raw.get("employer_financial_health_flag"),
        historical_default_rate=raw.get("historical_default_rate"),
    )
    db.add(company)
    db.flush()  # assign company.id

    policy_service.provision_default_policy(db, company.id, created_by=principal.user_id)

    audit_service.record_event(
        db, company_id=company.id, actor_user_id=principal.user_id,
        action=AuditAction.CREATE, entity_type="company", entity_id=company.id,
        detail={"event": "company_created", "name": name},
    )
    return company


def get_company(db: Session, principal: Principal, company_id: uuid.UUID) -> Company:
    """Fetch a company. RLS confines a tenant to its own row; super_admin sees all."""
    company = db.execute(
        select(Company).where(Company.id == company_id)
    ).scalar_one_or_none()
    if company is None:
        raise NotFoundError("company not found")
    return company


def list_companies(db: Session) -> List[Company]:
    """List companies, ordered by name. Visibility is enforced entirely by RLS:
    the ``companies_rw`` policy is ``USING (id = current_company_id OR is_super)``,
    so a super_admin session sees every tenant and a tenant session sees only its
    own row — no filtering needed here. Companies are a low-cardinality tenant
    table, so an ordered full list is returned; pagination is deliberately
    deferred until a high-cardinality listing (e.g. users) actually needs it.
    """
    return list(db.execute(select(Company).order_by(Company.name)).scalars().all())
