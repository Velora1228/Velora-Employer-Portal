"""CSV bulk import: idempotent upsert, atomic reject, structured reporting."""
from Tests.conftest import access_for, bearer, make_company, make_user


def _admin(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "admin@acme.com", "company_admin")
    return bearer(access_for(client, "admin@acme.com"))


def _upload(client, hdr, data: bytes):
    return client.post("/api/v1/employees/import", headers=hdr,
                       files={"file": ("roster.csv", data, "text/csv")})


HEADER = b"employee_external_id,date_of_joining,employment_type,department\n"


def test_import_creates_then_upserts_idempotently(client, migrate_engine):
    hdr = _admin(client, migrate_engine)
    first = _upload(client, hdr, HEADER + b"E1,2024-01-01,full_time,Finance\nE2,2024-02-01,contract,Ops\n")
    assert first.status_code == 200
    assert first.json() == {**first.json(), "applied": True, "created": 2, "updated": 0, "failed": 0}

    # Re-upload: one changed, one new -> upsert (1 updated, 1 created), no dupes.
    second = _upload(client, hdr, HEADER + b"E1,2024-01-01,full_time,Legal\nE3,2024-03-01,part_time,Ops\n")
    assert second.status_code == 200
    body = second.json()
    assert body["applied"] and body["created"] == 1 and body["updated"] == 1

    total = client.get("/api/v1/employees", headers=hdr).json()["items"]
    assert len(total) == 3


def test_bad_row_rejects_entire_batch_atomically(client, migrate_engine):
    hdr = _admin(client, migrate_engine)
    before = len(client.get("/api/v1/employees", headers=hdr).json()["items"])
    r = _upload(client, hdr, HEADER + b"E1,2024-01-01,full_time,Ops\nE2,not-a-date,alien,Ops\n")
    assert r.status_code == 422
    assert r.json()["applied"] is False and r.json()["failed"] == 1
    after = len(client.get("/api/v1/employees", headers=hdr).json()["items"])
    assert before == after  # nothing written


def test_unknown_column_is_file_level_error(client, migrate_engine):
    hdr = _admin(client, migrate_engine)
    r = _upload(client, hdr, b"employee_external_id,salary\nE1,999\n")
    assert r.status_code == 422
    assert any("unknown column" in e for e in r.json()["file_errors"])


def test_in_file_duplicate_detected(client, migrate_engine):
    hdr = _admin(client, migrate_engine)
    r = _upload(client, hdr, HEADER + b"E5,2024-01-01,full_time,Ops\nE5,2024-01-01,contract,Ops\n")
    assert r.status_code == 422
    assert r.json()["applied"] is False
    row2 = r.json()["rows"][1]
    assert any("duplicate" in e["message"] for e in row2["errors"])


def test_import_requires_permission(client, migrate_engine):
    cid = make_company(migrate_engine, "Acme")
    make_user(migrate_engine, cid, "fin@acme.com", "finance_officer")  # read-only
    hdr = bearer(access_for(client, "fin@acme.com"))
    r = _upload(client, hdr, HEADER + b"E1,2024-01-01,full_time,Ops\n")
    assert r.status_code == 403
