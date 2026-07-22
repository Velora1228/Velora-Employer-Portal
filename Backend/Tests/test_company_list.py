"""GET /companies is the first cross-tenant read. Visibility is enforced purely
by RLS (companies_rw: USING (id = current_company_id OR is_super)), so this
verifies the two ends of that policy at the service layer (the route is a thin
delegate): a super_admin session sees every tenant; a tenant session sees only
its own company.
"""
from App.Db.session import tenant_session
from App.Services import company_service
from Tests.conftest import make_company


def test_super_admin_lists_all_companies(migrate_engine):
    make_company(migrate_engine, "Acme")
    make_company(migrate_engine, "Globex")
    with tenant_session(None, is_super_admin=True) as db:
        names = {c.name for c in company_service.list_companies(db)}
    assert {"Acme", "Globex"} <= names


def test_tenant_session_sees_only_its_own_company(migrate_engine):
    acme = make_company(migrate_engine, "Acme")
    make_company(migrate_engine, "Globex")
    with tenant_session(acme) as db:
        names = [c.name for c in company_service.list_companies(db)]
    assert names == ["Acme"]
