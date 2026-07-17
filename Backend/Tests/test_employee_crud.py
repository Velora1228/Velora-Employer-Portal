"""Employee CRUD + lifecycle over HTTP."""
from Tests.conftest import access_for, bearer, make_company, make_user


def _admin(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "admin@acme.com", "company_admin")
    return cid, bearer(access_for(client, "admin@acme.com"))


def _create(client, hdr, ext="E1", **over):
    body = {"employee_external_id": ext, "date_of_joining": "2024-01-01",
            "employment_type": "full_time"}
    body.update(over)
    return client.post("/api/v1/employees", headers=hdr, json=body)


def test_create_read_update_lifecycle(client, migrate_engine):
    _, hdr = _admin(client, migrate_engine)
    r = _create(client, hdr, department="Finance")
    assert r.status_code == 201
    emp = r.json()
    assert emp["status"] == "active" and emp["department"] == "Finance"
    eid = emp["id"]

    got = client.get("/api/v1/employees/%s" % eid, headers=hdr)
    assert got.status_code == 200 and got.json()["employee_external_id"] == "E1"

    patched = client.patch("/api/v1/employees/%s" % eid, headers=hdr,
                           json={"department": "Legal", "job_role": "Counsel"})
    assert patched.status_code == 200
    assert patched.json()["department"] == "Legal"
    assert patched.json()["job_role"] == "Counsel"

    assert client.post("/api/v1/employees/%s/deactivate" % eid, headers=hdr).json()["status"] == "inactive"
    assert client.post("/api/v1/employees/%s/archive" % eid, headers=hdr).json()["status"] == "archived"


def test_duplicate_external_id_conflicts(client, migrate_engine):
    _, hdr = _admin(client, migrate_engine)
    assert _create(client, hdr, "DUP").status_code == 201
    dup = _create(client, hdr, "DUP")
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "conflict"


def test_validation_errors_are_structured(client, migrate_engine):
    _, hdr = _admin(client, migrate_engine)
    r = client.post("/api/v1/employees", headers=hdr,
                    json={"employee_external_id": "E1", "date_of_joining": "nope",
                          "employment_type": "wizard"})
    assert r.status_code == 422
    fields = {e["field"] for e in r.json()["error"]["details"]["errors"]}
    assert {"date_of_joining", "employment_type"} <= fields


def test_unknown_field_rejected_by_schema(client, migrate_engine):
    _, hdr = _admin(client, migrate_engine)
    r = client.post("/api/v1/employees", headers=hdr,
                    json={"employee_external_id": "E1", "date_of_joining": "2024-01-01",
                          "employment_type": "full_time", "salary": 5000})
    assert r.status_code == 422  # extra=forbid


def test_get_missing_employee_404(client, migrate_engine):
    import uuid
    _, hdr = _admin(client, migrate_engine)
    r = client.get("/api/v1/employees/%s" % uuid.uuid4(), headers=hdr)
    assert r.status_code == 404


def test_history_events(client, migrate_engine):
    _, hdr = _admin(client, migrate_engine)
    eid = _create(client, hdr, "E1").json()["id"]
    add = client.post("/api/v1/employees/%s/history" % eid, headers=hdr,
                      json={"event_type": "promotion", "event_date": "2024-06-01"})
    assert add.status_code == 201
    lst = client.get("/api/v1/employees/%s/history" % eid, headers=hdr)
    assert lst.status_code == 200 and len(lst.json()) == 1
    assert lst.json()[0]["event_type"] == "promotion"
