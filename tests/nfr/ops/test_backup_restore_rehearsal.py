"""TC-NFR-14-01(OPS): restore from a backup within 8 hours (NFR-14, architecture section 4 'recovery drill').
Plus the measurable half of NFR-15 / NFR-18 as LOCAL checks; ``TC-NFR-15-01(OPS)`` itself stays skipped (see the end).

Local rehearsal (PD-18 recommendation 1: development PC, single host):
  1. build a throwaway schema ``test_<hex>`` and fill it through the real API (users, farm, work, sales, uploaded photos);
  2. ``pg_dump -n <schema> -Fc`` (schema-limited: production ``public`` is neither read nor written) + archive of the upload volume;
  3. DROP the schema and delete the upload directory (the 'disaster');
  4. ``pg_restore`` + unpack the archive;
  5. compare row counts of every table, the newest timestamps and the SHA-256 of every uploaded file;
  6. start the application on the restored schema: ``/health``, a login with the restored hash, a representative read API;
  7. report each step's seconds and the total, and require total < 8 h.
Limit stated in the runbook draft: dataset is small (hundreds of rows), single host, no network copy; a deployment rehearsal
and a production-sized restore time are Gate 5/6 work.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import os
import shutil
import time
from pathlib import Path

import backup_tools as B
import pytest
from fastapi.testclient import TestClient
from PIL import Image

REPORT = Path(__file__).resolve().parents[3] / "docs" / "orchestration" / "ops_checks" / "nfr14_restore_rehearsal_result.json"


def _jpeg(n: int) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (32 + n, 32), (n * 20 % 250, 90, 160)).save(buf, "JPEG")
    return buf.getvalue()


def _counts(conn, schema):
    cur = conn.cursor()
    cur.execute("SELECT c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = %s AND c.relkind = 'r' ORDER BY 1", (schema,))
    out = {}
    for (name,) in cur.fetchall():
        cur.execute(f'SELECT count(*) FROM "{schema}"."{name}"')  # noqa: S608 - names from the catalog
        out[name] = cur.fetchone()[0]
    cur.close()
    return out


def _newest(conn, schema):
    cur = conn.cursor()
    out = {}
    for table, col in (("audit_log", "performed_at"), ("work_log", "created_at"), ("sales_log", "created_at"),
                       ("access_log", "occurred_at"), ("work_log_photo", "created_at")):
        cur.execute(f'SELECT max("{col}") FROM "{schema}"."{table}"')
        out[table] = cur.fetchone()[0]
    cur.close()
    return out


def test_TC_NFR_14_01_OPS_restore_from_backup_resumes_service_well_inside_8_hours(tmp_path, jwt_key):
    import test_permission_matrix as PM
    from app.core.config import Settings
    from app.core.db import build_engine
    from app.db import migrate
    from app.db.conn import admin_connect, drop_schema, load_env
    from app.db.devschema import grant_app_user
    from app.integrations.storage import LocalStorage
    from app.main import create_app

    load_env()
    steps: dict[str, float] = {}
    schema = migrate.new_schema_name()
    uploads = tmp_path / "uploads"
    uploads.mkdir()
    try:
        # 1. build + fill ------------------------------------------------------------------------------------------
        t0 = time.perf_counter()
        migrate.create_schema(schema)
        migrate.apply_all(schema)
        conn = admin_connect(schema)
        conn.autocommit = True
        grant_app_user(conn, schema)
        settings = Settings(database_url=os.environ["DATABASE_URL"], dev_schema=schema, jwt_secret_key=jwt_key,
                            upload_root=str(uploads))
        engine = build_engine(settings)
        app = create_app(settings=settings, engine=engine)
        app.state.file_storage = LocalStorage(uploads)
        client = TestClient(app, raise_server_exceptions=False)
        world = PM.World(app, client, conn, schema)
        fo = world.headers["FARM_OWNER"]
        log_id, _p = world.own_photo["FARM_OWNER"]
        for n in range(3):  # three real uploads through the API: rows + files on the volume
            r = client.post(f"/api/v1/work-logs/{log_id}/photos", params={"farm_business_id": str(world.farm)}, headers=fo,
                            data={"channel": "PC", "description": f"복구 리허설 {n}"}, files={"file": ("a.jpg", _jpeg(n), "image/jpeg")})
            assert r.status_code == 201, r.text
        steps["seed_seconds"] = time.perf_counter() - t0
        before_counts, before_newest, before_files = _counts(conn, schema), _newest(conn, schema), B.tree_hashes(uploads)
        assert len(before_files) == 3 and sum(before_counts.values()) > 300
        cur = conn.cursor()
        cur.execute("SELECT now()")
        backup_at = cur.fetchone()[0]
        cur.close()

        # 2. backup ------------------------------------------------------------------------------------------------
        dump, archive = tmp_path / "farm.dump", tmp_path / "uploads.tar.gz"
        steps["db_backup_seconds"] = B.dump_schema(schema, dump)
        steps["upload_archive_seconds"] = B.archive_dir(uploads, archive)
        assert dump.stat().st_size > 10_000 and archive.stat().st_size > 100

        # a write AFTER the backup: it must be the (only) thing that the restore loses -> RPO evidence
        post_backup = world.rf.insert("work_log", crop_cycle_id=world.cycle["crop_cycle_id"],
                                      user_id=world.users["FARM_OWNER"]["app_user_id"], log_date=dt.date(2026, 2, 3))
        lost_id = post_backup["work_log_id"]

        # 3. disaster ----------------------------------------------------------------------------------------------
        engine.dispose()
        conn.close()
        drop_schema(schema)
        shutil.rmtree(uploads)
        check = admin_connect()
        cur = check.cursor()
        cur.execute("SELECT count(*) FROM pg_namespace WHERE nspname = %s", (schema,))
        assert cur.fetchone()[0] == 0
        cur.close()
        check.close()

        # 4. restore -----------------------------------------------------------------------------------------------
        steps["db_restore_seconds"] = B.restore_dump(dump)
        steps["upload_restore_seconds"] = B.restore_archive(archive, tmp_path)
        restored_uploads = tmp_path / "uploads"
        assert restored_uploads.is_dir()

        # 5. compare -----------------------------------------------------------------------------------------------
        t5 = time.perf_counter()
        conn2 = admin_connect(schema)
        conn2.autocommit = True
        grant_app_user(conn2, schema)  # the runbook step 'give the application account its grants on the schema'
        after_counts, after_newest = _counts(conn2, schema), _newest(conn2, schema)
        diff = {t: (before_counts[t], after_counts.get(t)) for t in before_counts if before_counts[t] != after_counts.get(t)}
        assert diff == {}, diff
        assert set(after_counts) == set(before_counts)
        assert after_newest == before_newest, "newest timestamps differ"
        cur = conn2.cursor()
        cur.execute("SELECT count(*) FROM work_log WHERE work_log_id = %s", (str(lost_id),))
        assert cur.fetchone()[0] == 0, "a write made after the backup survived the restore: the backup was not a point in time"
        cur.execute("SELECT max(performed_at) FROM audit_log")
        newest_audit = cur.fetchone()[0]
        cur.close()
        tree = B.tree_hashes(restored_uploads)
        assert tree, "no files restored"
        assert tree == before_files, "uploaded files differ after restore"

        # 6. resume service ----------------------------------------------------------------------------------------
        settings2 = Settings(database_url=os.environ["DATABASE_URL"], dev_schema=schema, jwt_secret_key=jwt_key,
                             upload_root=str(restored_uploads))
        engine2 = build_engine(settings2)
        app2 = create_app(settings=settings2, engine=engine2)
        app2.state.file_storage = LocalStorage(restored_uploads)
        c2 = TestClient(app2, raise_server_exceptions=False)
        assert c2.get("/api/v1/health").json() == {"status": "ok"}
        user = world.users["FARM_OWNER"]
        login = c2.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
        assert login.status_code == 200, login.status_code
        h = {"Authorization": "Bearer " + login.json()["access_token"]}
        me = c2.get("/api/v1/auth/me", headers=h)
        assert me.status_code == 200 and me.json()["memberships"], me.text[:200]
        listing = c2.get("/api/v1/work-logs", params={"farm_business_id": str(world.farm)}, headers=h)
        assert listing.status_code == 200, listing.status_code
        cur = conn2.cursor()
        cur.execute("SELECT photo_id FROM work_log_photo WHERE description LIKE '복구 리허설%' LIMIT 1")
        photo = cur.fetchone()[0]
        cur.close()
        served = c2.get(f"/api/v1/files/{photo}", headers=h)
        assert served.status_code == 200 and served.content[:2] == b"\xff\xd8", "restored photo is not served"
        steps["verify_and_resume_seconds"] = time.perf_counter() - t5
        engine2.dispose()
        conn2.close()

        # 7. time --------------------------------------------------------------------------------------------------
        recovery = steps["db_restore_seconds"] + steps["upload_restore_seconds"] + steps["verify_and_resume_seconds"]
        steps["recovery_seconds_total"] = recovery
        loss = (dt.datetime.now(dt.UTC) - backup_at).total_seconds()
        steps["data_loss_window_seconds_in_this_run"] = loss
        report = {
            "tc": "TC-NFR-14-01(OPS)", "environment": "dev PC single host, PostgreSQL 15 client tools, schema-limited dump",
            "steps_seconds": {k: round(v, 2) for k, v in steps.items()},
            "dump_bytes": dump.stat().st_size, "archive_bytes": archive.stat().st_size,
            "tables": len(before_counts), "rows": sum(before_counts.values()), "files": len(before_files),
            "newest_audit_at_restore": str(newest_audit), "rto_limit_seconds": int(B.RTO.total_seconds()),
        }
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("REHEARSAL", json.dumps(report["steps_seconds"], ensure_ascii=False))
        assert recovery < B.RTO.total_seconds(), f"recovery {recovery:.0f}s exceeds the 8 hour RTO"
    finally:
        try:
            drop_schema(schema)
        except Exception:  # noqa: BLE001 - cleanup must not hide the assertion above
            pass


def test_LOCAL_14_restore_is_schema_limited_and_never_touches_public(tmp_path):
    """The dump holds objects of the temporary schema only; its table list contains no public table (WO-505 stop rule)."""
    import subprocess

    from app.db import migrate
    from app.db.conn import drop_schema

    schema = migrate.new_schema_name()
    try:
        migrate.create_schema(schema)
        migrate.apply_all(schema)
        out = tmp_path / "x.dump"
        B.dump_schema(schema, out)
        listing = subprocess.run(["pg_restore", "-l", str(out)], capture_output=True, text=True, encoding="utf-8", errors="replace",
                                 env=B.pg_env()).stdout
        tables = [ln for ln in listing.splitlines() if " TABLE " in ln]
        assert tables, listing[:300]
        assert all(f" {schema} " in ln for ln in tables), [ln for ln in tables if f" {schema} " not in ln][:5]
        assert " public " not in "\n".join(ln for ln in tables)
    finally:
        drop_schema(schema)


@pytest.mark.skip(reason="Gate 5: the daily 02:00 backup schedule and the 14-generation rotation job are deployment artifacts "
                  "that do not exist yet; local rehearsal (LOCAL-14/LOCAL-15) proves the restore point and the loss window only")
def test_TC_NFR_15_01_OPS_backup_schedule_once_a_day_and_recovery_point_within_24_hours():
    raise AssertionError("not executable before the Gate 5 backup artifacts exist")
