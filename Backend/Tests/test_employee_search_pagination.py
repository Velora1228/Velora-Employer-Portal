"""Search, filtering, and keyset pagination."""
from Tests.conftest import access_for, bearer, make_company, make_user


def _seed(client, migrate_engine, n=7):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "admin@acme.com", "company_admin")
    hdr = bearer(access_for(client, "admin@acme.com"))
    for i in range(n):
        client.post("/api/v1/employees", headers=hdr, json={
            "employee_external_id": "E%02d" % i,
            "date_of_joining": "2024-01-01",
            "employment_type": "full_time" if i % 2 == 0 else "contract",
            "department": "Finance" if i % 2 == 0 else "Ops",
        })
    return hdr


def test_keyset_pagination_walks_all_without_gaps_or_dupes(client, migrate_engine):
    hdr = _seed(client, migrate_engine, 7)
    seen, cursor, pages = [], None, 0
    while True:
        params = {"limit": 3}
        if cursor:
            params["cursor"] = cursor
        page = client.get("/api/v1/employees", headers=hdr, params=params).json()
        seen.extend(e["employee_external_id"] for e in page["items"])
        pages += 1
        cursor = page["next_cursor"]
        if not cursor:
            break
        assert pages < 10  # guard against infinite loop
    assert len(seen) == 7
    assert len(set(seen)) == 7           # no duplicates across pages
    assert seen == sorted(seen)          # stable order


def test_filter_by_department_and_type(client, migrate_engine):
    hdr = _seed(client, migrate_engine, 6)
    fin = client.get("/api/v1/employees", headers=hdr, params={"department": "Finance"}).json()
    assert all(e["department"] == "Finance" for e in fin["items"])
    contract = client.get("/api/v1/employees", headers=hdr,
                          params={"employment_type": "contract"}).json()
    assert all(e["employment_type"] == "contract" for e in contract["items"])


def test_filter_by_status(client, migrate_engine):
    hdr = _seed(client, migrate_engine, 4)
    first = client.get("/api/v1/employees", headers=hdr).json()["items"][0]
    client.post("/api/v1/employees/%s/archive" % first["id"], headers=hdr)
    archived = client.get("/api/v1/employees", headers=hdr, params={"status": "archived"}).json()
    assert len(archived["items"]) == 1
    active = client.get("/api/v1/employees", headers=hdr, params={"status": "active"}).json()
    assert len(active["items"]) == 3


def test_search_query(client, migrate_engine):
    hdr = _seed(client, migrate_engine, 5)
    r = client.get("/api/v1/employees", headers=hdr, params={"q": "E03"}).json()
    assert [e["employee_external_id"] for e in r["items"]] == ["E03"]


def test_invalid_cursor_rejected(client, migrate_engine):
    hdr = _seed(client, migrate_engine, 2)
    r = client.get("/api/v1/employees", headers=hdr, params={"cursor": "!!!not-base64!!!"})
    assert r.status_code == 422
