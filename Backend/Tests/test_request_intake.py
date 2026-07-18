"""Advance-request intake: ownership resolution, validation, and read scoping.

Exercised at the service layer (inside a real RLS session) so the tenancy and
ownership rules are proven against Postgres, not mocked. The HTTP surface and
cross-tenant isolation are covered in Phase 5's API tests."""
import uuid

import pytest

from App.Core.enums import RequestStatus, UserRole
from App.Core.errors import NotFoundError, ValidationError
from App.Db.session import tenant_session
from App.Services import request_service
from Tests.conftest import make_company, make_employee, principal_for


def _emp_principal(cid, eid):
    return principal_for(UserRole.EMPLOYEE, cid, employee_id=eid)


def _hr_principal(cid):
    return principal_for(UserRole.HR_MANAGER, cid)


def test_employee_creates_request_for_self(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    with tenant_session(cid) as db:
        req = request_service.create_request(
            db, _emp_principal(cid, eid),
            {"requested_amount": 10000, "requested_period_months": 3, "purpose": "car"},
        )
        assert req.employee_id == eid
        assert req.status == RequestStatus.PENDING_ASSESSMENT
        assert req.requested_period_months == 3


def test_employee_cannot_request_for_another(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    mine = make_employee(migrate_engine, cid, "MINE")
    other = make_employee(migrate_engine, cid, "OTHER")
    with tenant_session(cid) as db:
        with pytest.raises(ValidationError):
            request_service.create_request(
                db, _emp_principal(cid, mine),
                {"employee_id": str(other), "requested_amount": 100,
                 "requested_period_months": 2},
            )


def test_hr_creates_on_behalf_requires_employee_id(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    with tenant_session(cid) as db:
        ok = request_service.create_request(
            db, _hr_principal(cid),
            {"employee_id": str(eid), "requested_amount": 500, "requested_period_months": 2},
        )
        assert ok.employee_id == eid
        with pytest.raises(ValidationError):
            request_service.create_request(
                db, _hr_principal(cid),
                {"requested_amount": 500, "requested_period_months": 2},
            )


def test_amount_and_period_are_validated(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    with tenant_session(cid) as db:
        with pytest.raises(ValidationError):
            request_service.create_request(
                db, _emp_principal(cid, eid),
                {"requested_amount": 0, "requested_period_months": 2})
        with pytest.raises(ValidationError):
            request_service.create_request(
                db, _emp_principal(cid, eid),
                {"requested_amount": 100, "requested_period_months": 0})


def test_unknown_employee_is_not_found(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    with tenant_session(cid) as db:
        with pytest.raises(NotFoundError):
            request_service.create_request(
                db, _hr_principal(cid),
                {"employee_id": str(uuid.uuid4()), "requested_amount": 100,
                 "requested_period_months": 2})


def test_inactive_employee_cannot_request(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    with tenant_session(cid, is_super_admin=True) as db:
        from sqlalchemy import text
        db.execute(text("UPDATE employees SET status='archived' WHERE id=:i"),
                   {"i": str(eid)})
    with tenant_session(cid) as db:
        with pytest.raises(ValidationError):
            request_service.create_request(
                db, _hr_principal(cid),
                {"employee_id": str(eid), "requested_amount": 100,
                 "requested_period_months": 2})


def test_read_scoping_employee_sees_only_own(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    e1 = make_employee(migrate_engine, cid, "E1")
    e2 = make_employee(migrate_engine, cid, "E2")
    with tenant_session(cid) as db:
        r1 = request_service.create_request(
            db, _emp_principal(cid, e1),
            {"requested_amount": 100, "requested_period_months": 2})
        r2 = request_service.create_request(
            db, _hr_principal(cid),
            {"employee_id": str(e2), "requested_amount": 200, "requested_period_months": 2})

        # e1 can read its own, not e2's
        assert request_service.get_request(db, _emp_principal(cid, e1), r1.id).id == r1.id
        with pytest.raises(NotFoundError):
            request_service.get_request(db, _emp_principal(cid, e1), r2.id)

        # e1's list shows only its request; HR sees both
        own = request_service.list_requests(
            db, _emp_principal(cid, e1), request_service.RequestQuery())
        assert {r.id for r in own.items} == {r1.id}
        allq = request_service.list_requests(
            db, _hr_principal(cid), request_service.RequestQuery())
        assert {r.id for r in allq.items} == {r1.id, r2.id}


def test_list_filters_by_status(app_engine, migrate_engine):
    cid = make_company(migrate_engine)
    eid = make_employee(migrate_engine, cid, "E1")
    with tenant_session(cid) as db:
        request_service.create_request(
            db, _hr_principal(cid),
            {"employee_id": str(eid), "requested_amount": 100, "requested_period_months": 2})
        pending = request_service.list_requests(
            db, _hr_principal(cid),
            request_service.RequestQuery(status=RequestStatus.PENDING_ASSESSMENT))
        approved = request_service.list_requests(
            db, _hr_principal(cid),
            request_service.RequestQuery(status=RequestStatus.APPROVED))
        assert len(pending.items) == 1 and len(approved.items) == 0
