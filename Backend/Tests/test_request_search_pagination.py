"""Reviewer queue: status filter + keyset pagination over the request list."""
from Tests.conftest import (
    access_for,
    bearer,
    make_company_with_policy,
    make_employee,
    make_user,
    set_employee,
)


def _setup(client, migrate_engine, n=3):
    cid = make_company_with_policy(migrate_engine)
    make_user(migrate_engine, cid, "hr@co.com", "hr_manager")
    hr = bearer(access_for(client, "hr@co.com"))
    ids = []
    for i in range(n):
        eid = make_employee(migrate_engine, cid, "E%d" % i)
        set_employee(migrate_engine, eid, net_salary=20000)
        rid = client.post("/api/v1/requests", headers=hr,
                          json={"employee_id": str(eid), "requested_amount": 1000,
                                "requested_period_months": 2}).json()["request"]["id"]
        ids.append(rid)
    return cid, hr, ids


def test_keyset_pagination_walks_all_without_overlap(client, migrate_engine):
    cid, hr, ids = _setup(client, migrate_engine, n=3)
    seen = []
    cursor = None
    for _ in range(5):  # guard against infinite loop
        url = "/api/v1/requests?limit=2" + (("&cursor=%s" % cursor) if cursor else "")
        page = client.get(url, headers=hr).json()
        seen.extend(item["id"] for item in page["items"])
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert sorted(seen) == sorted(ids)
    assert len(seen) == len(set(seen))  # no duplicates across pages


def test_status_filter(client, migrate_engine):
    cid, hr, ids = _setup(client, migrate_engine, n=2)
    ready = client.get("/api/v1/requests?status=ready_for_review", headers=hr).json()
    approved = client.get("/api/v1/requests?status=approved", headers=hr).json()
    assert len(ready["items"]) == 2
    assert len(approved["items"]) == 0
