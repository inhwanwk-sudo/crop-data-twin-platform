"""WO-007 integration tests: GET /api/v1/files/{file_id} (ADR-0084, ADR-0157 section 2, ADR-0087, ADR-0150).

No TC- prefix (common infrastructure; no FR/TC claim). Real PostgreSQL temp schema, local volume in tmp_path.
Owner checks registered here stand in for the domain WOs that register their own later.
"""
from __future__ import annotations

import uuid

import pytest
from files_helpers import login

TABLES = ("work_log_photo", "observation_photo", "evidence_photo")
PK = {"work_log_photo": "photo_id", "observation_photo": "photo_id", "evidence_photo": "evidence_photo_id"}


def _get(client, headers, file_id):
    return client.get(f"/api/v1/files/{file_id}", headers=headers)


@pytest.mark.parametrize("table", TABLES)
def test_owner_reads_the_file_from_each_of_the_three_tables(
    table, client, photo, member, farm, register_farm_checkers
):
    row, data = photo(table, farm)
    u = member("FARM_OWNER", farm)
    r = _get(client, login(client, u), row[PK[table]])
    assert r.status_code == 200, r.text
    assert r.content == data
    assert r.headers["content-type"] == "image/jpeg"
    assert "private" in r.headers["cache-control"] and "public" not in r.headers["cache-control"]
    assert r.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("table", TABLES)
def test_relative_key_is_never_exposed(table, client, photo, member, farm, register_farm_checkers):
    row, _ = photo(table, farm)
    key = row["file_url"]
    u = member("FARM_OWNER", farm)
    h = login(client, u)
    r = _get(client, h, row[PK[table]])
    blob = (str(dict(r.headers)) + r.text if r.headers["content-type"].startswith("text") else str(dict(r.headers)))
    assert key not in blob and key.split("/")[-1] not in blob
    assert "content-disposition" not in {k.lower() for k in r.headers} or key not in r.headers["content-disposition"]
    # error bodies do not leak it either
    missing = _get(client, h, uuid.uuid4())
    assert key not in missing.text


@pytest.mark.parametrize("table", TABLES)
def test_member_of_another_farm_is_403_and_gets_no_bytes(
    table, client, photo, member, farm, farm_b, register_farm_checkers
):
    row, data = photo(table, farm)
    outsider = member("FARM_OWNER", farm_b)
    r = _get(client, login(client, outsider), row[PK[table]])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"
    assert data not in r.content


def test_role_without_the_view_permission_is_403(client, photo, member, farm, register_farm_checkers, rows_with_role):
    """A member of the right farm whose role lacks the parent record's view permission is refused (intersection)."""
    row, _ = photo("evidence_photo", farm)
    role = rows_with_role("DISASTER_VIEW", present=False)
    u = member(role, farm)
    r = _get(client, login(client, u), row["evidence_photo_id"])
    assert r.status_code == 403


@pytest.fixture()
def rows_with_role(admin):
    """Pick an existing role code that does (present=True) or does not (False) hold the permission."""

    def _pick(code: str, *, present: bool) -> str:
        cur = admin.cursor()
        cur.execute(
            """SELECT r.role_code FROM (SELECT DISTINCT role_code FROM role_permission) r
                WHERE (EXISTS (SELECT 1 FROM role_permission rp JOIN permission p ON p.permission_id = rp.permission_id
                                WHERE rp.role_code = r.role_code AND p.permission_code = %s)) = %s
                ORDER BY 1 LIMIT 1""",
            (code, present),
        )
        got = cur.fetchone()
        cur.close()
        assert got, "no role found for the scenario"
        return got[0]

    return _pick


def test_anonymous_is_401(client, photo, farm, register_farm_checkers):
    row, _ = photo("work_log_photo", farm)
    r = client.get(f"/api/v1/files/{row['photo_id']}")
    assert r.status_code == 401 and r.json()["error_code"] == "AUTH_REQUIRED"


@pytest.mark.parametrize("table", ["work_log_photo", "evidence_photo"])
def test_cancelled_photo_is_404_even_for_the_owner(table, client, photo, member, farm, register_farm_checkers):
    row, data = photo(table, farm, cancelled=True)
    u = member("FARM_OWNER", farm)
    r = _get(client, login(client, u), row[PK[table]])
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND"
    assert data not in r.content


def test_cancelled_is_404_before_the_permission_check_runs(client, photo, member, farm, farm_b):
    """A cancelled photo does not reveal whether the caller may see the parent record (404 for everyone)."""
    from app.core import files

    seen: list[str] = []
    files.register_file_owner_check("work_log_photo", lambda conn, uid, row: seen.append("x") or True)
    row, _ = photo("work_log_photo", farm, cancelled=True)
    outsider = member("FARM_OWNER", farm_b)
    r = _get(client, login(client, outsider), row["photo_id"])
    assert r.status_code == 404 and seen == []


def test_unknown_id_is_404_and_malformed_id_is_400(client, member, farm):
    h = login(client, member("FARM_OWNER", farm))
    r = _get(client, h, uuid.uuid4())
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND"
    bad = client.get("/api/v1/files/not-a-uuid", headers=h)
    assert bad.status_code == 400 and bad.json()["error_code"] == "VALIDATION_FAILED"


def test_lookup_order_is_work_log_then_observation_then_evidence(client, photo, member, farm):
    from app.core import files

    calls: list[str] = []
    for t in TABLES:
        files.register_file_owner_check(t, lambda conn, uid, row, t=t: calls.append(t) or True)
    u = member("FARM_OWNER", farm)
    h = login(client, u)
    for t in TABLES:
        calls.clear()
        row, _ = photo(t, farm)
        assert _get(client, h, row[PK[t]]).status_code == 200
        assert calls == [t]
    assert files.FILE_TABLES == (
        ("work_log_photo", "photo_id"),
        ("observation_photo", "photo_id"),
        ("evidence_photo", "evidence_photo_id"),
    )


def test_checker_receives_the_user_and_the_photo_row(client, photo, member, farm):
    from app.core import files

    captured: dict = {}

    def chk(conn, user_id, row) -> bool:
        captured.update(user_id=user_id, row=dict(row))
        return True

    files.register_file_owner_check("work_log_photo", chk)
    u = member("FARM_OWNER", farm)
    row, _ = photo("work_log_photo", farm)
    assert _get(client, login(client, u), row["photo_id"]).status_code == 200
    assert str(captured["user_id"]) == str(u["app_user_id"])
    assert str(captured["row"]["work_log_id"]) == str(row["work_log_id"])


def test_checker_returning_false_is_403(client, photo, member, farm):
    from app.core import files

    files.register_file_owner_check("work_log_photo", lambda conn, uid, row: False)
    row, data = photo("work_log_photo", farm)
    r = _get(client, login(client, member("FARM_OWNER", farm)), row["photo_id"])
    assert r.status_code == 403 and data not in r.content


def test_no_registered_checker_fails_closed(client, photo, member, farm):
    """Until a domain registers its check, nothing is served (no accidental public file)."""
    row, data = photo("work_log_photo", farm)
    r = _get(client, login(client, member("FARM_OWNER", farm)), row["photo_id"])
    assert r.status_code == 403 and data not in r.content


def test_checker_exception_is_propagated_as_its_app_error(client, photo, member, farm):
    from app.core import files
    from app.core.errors import PERMISSION_DENIED, AppError

    def chk(conn, uid, row):
        raise AppError(PERMISSION_DENIED, "no")

    files.register_file_owner_check("work_log_photo", chk)
    row, _ = photo("work_log_photo", farm)
    r = _get(client, login(client, member("FARM_OWNER", farm)), row["photo_id"])
    assert r.status_code == 403 and r.json()["error_code"] == "PERMISSION_DENIED"


def test_register_rejects_unknown_table_and_duplicates():
    from app.core import files

    with pytest.raises(ValueError):
        files.register_file_owner_check("growth_stage_photo", lambda c, u, r: True)  # legacy table is not served
    files.register_file_owner_check("work_log_photo", lambda c, u, r: True)
    with pytest.raises(ValueError):
        files.register_file_owner_check("work_log_photo", lambda c, u, r: True)


def test_missing_file_on_disk_is_404_not_500(client, photo, member, farm, register_farm_checkers):
    row, _ = photo("work_log_photo", farm, write_file=False)
    r = _get(client, login(client, member("FARM_OWNER", farm)), row["photo_id"])
    assert r.status_code == 404 and r.json()["error_code"] == "NOT_FOUND"


@pytest.mark.parametrize("bad_key", ["../../etc/passwd", "/etc/passwd", "C:/Windows/win.ini", "a/../../b.jpg"])
def test_unsafe_stored_key_is_never_read(bad_key, client, photo, member, farm, register_farm_checkers, tmp_path):
    outside = tmp_path / "outside.txt"
    outside.write_bytes(b"SECRET-OUTSIDE")
    row, _ = photo("work_log_photo", farm, file_url=bad_key)
    r = _get(client, login(client, member("FARM_OWNER", farm)), row["photo_id"])
    assert r.status_code == 404 and b"SECRET-OUTSIDE" not in r.content


def test_no_public_static_path_exists(client, app, photo, member, farm, register_farm_checkers, storage):
    """The upload volume is not mounted anywhere: a direct URL to a stored file never returns it."""
    row, data = photo("work_log_photo", farm)
    key = row["file_url"]
    for url in (f"/{key}", f"/uploads/{key}", f"/static/{key}", f"/media/{key}", f"/api/v1/uploads/{key}",
                f"/api/v1/files/{key}", f"/data/uploads/{key}"):
        r = client.get(url)
        assert r.status_code in (404, 400, 401, 405), (url, r.status_code)
        assert data not in r.content, url
    from starlette.routing import Mount

    assert not [r for r in app.routes if isinstance(r, Mount)]
    assert storage.exists(key)  # the file really is there; it is just not reachable by URL


def test_head_and_non_get_methods_do_not_serve_files(client, photo, member, farm, register_farm_checkers):
    row, data = photo("work_log_photo", farm)
    h = login(client, member("FARM_OWNER", farm))
    for method in ("post", "put", "patch", "delete"):
        r = getattr(client, method)(f"/api/v1/files/{row['photo_id']}", headers=h)
        assert r.status_code == 405 and data not in r.content


def test_upload_service_output_is_served_clean_end_to_end(client, rf, member, farm, storage, register_farm_checkers):
    """store_upload -> relative key in the photo row -> GET /files/{id}: GPS is gone, key is relative, bytes match."""
    import io

    from app.core import files
    from PIL import Image

    im = Image.new("RGB", (40, 20), (5, 5, 5))
    exif = Image.Exif()
    exif[0x8825] = {1: "N", 2: (34.0, 59.0, 0.0), 3: "E", 4: (126.0, 24.0, 0.0)}  # fake test coordinates
    buf = io.BytesIO()
    im.save(buf, "JPEG", exif=exif)
    stored = files.store_upload(buf.getvalue(), storage=storage)
    assert not stored.relative_key.startswith("/") and ":" not in stored.relative_key

    field = rf.insert("field", farm_business_id=farm)
    cycle = rf.insert("crop_cycle", farm_business_id=farm, field_id=field["field_id"])
    wl = rf.insert("work_log", crop_cycle_id=cycle["crop_cycle_id"])
    row = rf.insert("work_log_photo", work_log_id=wl["work_log_id"], file_url=stored.relative_key)

    r = _get(client, login(client, member("FARM_OWNER", farm)), row["photo_id"])
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
    served = Image.open(io.BytesIO(r.content))
    assert not dict(served.getexif().get_ifd(0x8825)) and served.size == (40, 20)
