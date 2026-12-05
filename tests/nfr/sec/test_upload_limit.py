"""TC-NFR-09-01(SEC): file upload limit of 10 MB (NFR-09, ADR-0084, ADR-0087, ADR-0163 section 3, architecture section 7).

Pass criteria (case Expected 'allow / reject'): exactly 10 MiB is accepted, 10 MiB + 1 byte is refused with 413 (the case text
says 400; the approved specification - ADR-0084 decision 3, architecture v1.2 section 7, Core API spec - says 413, so the
specification wins and the case is corrected with its original text kept, see QA-WO-505), a wrong format is 415, a refusal
stores nothing (no photo row, no file) and the endpoint never buffers more than the limit plus one byte.

Every upload endpoint is covered. The inventory is taken from the code, so a NEW upload endpoint fails the inventory test until
it is added here.
"""
from __future__ import annotations

import io
import re
from pathlib import Path

import pytest
from PIL import Image

LIMIT = 10 * 1024 * 1024
BACKEND_APP = Path(__file__).resolve().parents[3] / "backend" / "app"

# modules whose router reads a multipart file; the key is the module folder, the value the endpoints this file drives
UPLOAD_MODULES = {
    "work_log_photo": ["POST /work-logs/{id}/photos"],
    "growth": ["POST /growth-observations/{id}/photos"],
    "pest": ["POST /pest-logs/{id}/photos"],
    "disaster": ["POST /disaster-logs (evidence_photos)", "POST /disaster-logs/{id}/evidence-photos"],
    "storage_disposal": ["POST /storage-lots/{id}/disposals (evidence_photos)", "POST /inventory-txns/{id}/evidence-photos"],
}


def jpeg_of_size(total: int) -> bytes:
    """A valid JPEG whose length is exactly ``total`` bytes (trailing bytes after the EOI marker are ignored by decoders)."""
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (30, 140, 60)).save(buf, "JPEG")
    raw = buf.getvalue()
    assert len(raw) < total
    return raw + b"\x00" * (total - len(raw))


@pytest.fixture(scope="module")
def world(nfr_world):
    return nfr_world


def _stored_files(storage) -> int:
    root = Path(storage.root) if hasattr(storage, "root") else Path(str(storage._root))  # noqa: SLF001
    return sum(1 for p in root.rglob("*") if p.is_file())


def _photo_rows(conn) -> int:
    cur = conn.cursor()
    n = 0
    for t in ("work_log_photo", "observation_photo", "evidence_photo"):
        cur.execute(f"SELECT count(*) FROM {t}")  # noqa: S608 - fixed names
        n += cur.fetchone()[0]
    cur.close()
    return n


def _disaster_rows(conn) -> int:
    cur = conn.cursor()
    cur.execute("SELECT (SELECT count(*) FROM disaster_log) + (SELECT count(*) FROM inventory_txn)")
    n = cur.fetchone()[0]
    cur.close()
    return n


def _targets(world):
    """(label, send(data, name='x.jpg') -> response) for every upload endpoint, called as FARM_OWNER of the farm."""
    client, ids, h = world.client, world.ids, world.headers["FARM_OWNER"]
    cycle = ids["crop_cycle_id"]
    q = {"farm_business_id": str(world.farm)}
    fo_log = world.own_photo["FARM_OWNER"][0]

    def code(group: str, detail_code: str):
        cur = world.conn.cursor()
        cur.execute("SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id) "
                    "WHERE c.category_group = %s AND d.detail_code = %s", (group, detail_code))
        r = cur.fetchone()
        cur.close()
        return str(r[0])

    typhoon = code("DISASTER_TYPE", "TYPHOON")

    def one(path):
        return lambda data, name="x.jpg", ctype="image/jpeg": client.post(
            path, params=q, headers=h, data={"channel": "PC", "description": "10MB test"},
            files={"file": (name, data, ctype)})

    def disaster_create(data, name="x.jpg", ctype="image/jpeg"):
        return client.post("/api/v1/disaster-logs", params=q, headers=h,
                           data={"crop_cycle_id": str(cycle), "disaster_detail_id": typhoon, "start_date": "2027-05-10",
                                 "damaged_area_m2": "10"},
                           files=[("evidence_photos", (name, data, ctype))])

    # a disposal needs a running crop cycle with a harvest and a lot with stock (its own rows, the shared world is untouched)
    from factories.memberships import create_field_with_cycle

    _f, run_cycle = create_field_with_cycle(world.rf, world.farm)
    cur = world.conn.cursor()
    cur.execute("UPDATE crop_cycle SET status = 'IN_PROGRESS' WHERE crop_cycle_id = %s", (run_cycle["crop_cycle_id"],))
    cur.close()
    import datetime as dt
    world.rf.insert("harvest_log", crop_cycle_id=run_cycle["crop_cycle_id"], harvest_date=dt.date(2027, 5, 10),
                    raw_harvest_qty=100000, marketable_qty=100000, moisture_percent=20)
    run_lot = world.rf.insert("storage_lot", crop_cycle_id=run_cycle["crop_cycle_id"], initial_qty=100000, unit="kg",
                              stored_at=dt.date(2027, 5, 10))
    world.rf.insert("inventory_txn", storage_lot_id=run_lot["storage_lot_id"], txn_type="INBOUND", txn_qty=100000,
                    txn_date=dt.date(2027, 5, 10))

    def disposal_create(data, name="x.jpg", ctype="image/jpeg"):
        return client.post(f"/api/v1/storage-lots/{run_lot['storage_lot_id']}/disposals", params=q, headers=h,
                           data={"txn_qty": "1", "txn_date": "2027-05-11", "reason": "NFR-09 test", "channel": "PC"},
                           files=[("evidence_photos", (name, data, ctype))])

    return [
        ("work-log photo", one(f"/api/v1/work-logs/{fo_log}/photos")),
        ("growth photo", one(f"/api/v1/growth-observations/{ids['observation_id']}/photos")),
        ("pest photo", one(f"/api/v1/pest-logs/{ids['pest_log_id']}/photos")),
        ("disaster evidence", one(f"/api/v1/disaster-logs/{ids['disaster_log_id']}/evidence-photos")),
        ("stock evidence", one(f"/api/v1/inventory-txns/{ids['inventory_txn_id']}/evidence-photos")),
        ("disaster create", disaster_create),
        ("disposal create", disposal_create),
    ]


def test_TC_NFR_09_01_SEC_inventory_of_upload_endpoints_comes_from_the_code():
    found = set()
    for router in BACKEND_APP.glob("modules/*/router.py"):
        text = router.read_text(encoding="utf-8")
        if re.search(r"UploadFile|MAX_UPLOAD_BYTES|store_upload", text):
            found.add(router.parent.name)
    assert found == set(UPLOAD_MODULES), f"upload endpoints changed: code={sorted(found)} test={sorted(UPLOAD_MODULES)}"
    # the harvest weighing-slip photo has no upload API (RESULT-WO-322 assumption, ADR-0157 section 2): nothing to cover
    assert not any("weighing" in p.read_text(encoding="utf-8").lower() and "UploadFile" in p.read_text(encoding="utf-8")
                   for p in BACKEND_APP.glob("modules/harvest/*.py"))


def test_TC_NFR_09_01_SEC_exactly_10_MiB_is_accepted_on_every_endpoint(world, storage):
    data = jpeg_of_size(LIMIT)
    assert len(data) == LIMIT
    for label, send in _targets(world):
        before = _stored_files(storage)
        r = send(data)
        assert r.status_code == 201, (label, r.status_code, r.text[:200])
        assert _stored_files(storage) >= before + 1, label  # the cleaned copy is stored (stripped, re-encoded)


def test_TC_NFR_09_01_SEC_one_byte_over_is_413_and_nothing_is_stored(world, storage, admin_conn):
    data = jpeg_of_size(LIMIT + 1)
    for label, send in _targets(world):
        files_before, rows_before, parents_before = _stored_files(storage), _photo_rows(admin_conn), _disaster_rows(admin_conn)
        r = send(data)
        assert r.status_code == 413, (label, r.status_code, r.text[:200])
        body = r.json()
        assert {"error_code", "message", "correlation_id"} <= set(body), (label, sorted(body))
        assert _stored_files(storage) == files_before, f"{label}: a refused upload left a file"
        assert _photo_rows(admin_conn) == rows_before, f"{label}: a refused upload left a photo row"
        assert _disaster_rows(admin_conn) == parents_before, f"{label}: a refused upload created the parent record"


def test_TC_NFR_09_01_SEC_wrong_format_is_415_even_when_it_claims_to_be_a_jpeg(world, storage, admin_conn):
    cases = {
        "pdf": (b"%PDF-1.4\n" + b"0" * 2048, "scan.pdf", "application/pdf"),
        "text renamed to jpg": (b"hello" * 100, "photo.jpg", "image/jpeg"),
        "html renamed to jpg": (b"<html><script>alert(1)</script></html>", "photo.jpg", "image/jpeg"),
        "gif": (_gif(), "x.gif", "image/gif"),
    }
    for label, send in _targets(world):
        for what, (blob, name, ctype) in cases.items():
            files_before, rows_before = _stored_files(storage), _photo_rows(admin_conn)
            r = send(blob, name, ctype)
            assert r.status_code == 415, (label, what, r.status_code)
            assert _stored_files(storage) == files_before and _photo_rows(admin_conn) == rows_before, (label, what)


def _gif() -> bytes:
    buf = io.BytesIO()
    Image.new("P", (4, 4)).save(buf, "GIF")
    return buf.getvalue()


def test_TC_NFR_09_01_SEC_the_read_never_buffers_more_than_the_limit_plus_one_byte():
    """Static proof for every handler that reads the file: the read is bounded by ``MAX_UPLOAD_BYTES + 1``."""
    for module in UPLOAD_MODULES:
        text = (BACKEND_APP / "modules" / module / "router.py").read_text(encoding="utf-8")
        reads = re.findall(r"\.read\(([^)]*)\)", text)
        assert reads, module
        assert all("MAX_UPLOAD_BYTES" in r for r in reads), (module, reads)
