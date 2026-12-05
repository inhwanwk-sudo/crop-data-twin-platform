"""Shared helpers for master_code tests (kept out of conftest so test files can import them)."""
from __future__ import annotations

API = "/api/v1"
ALLOWED_MANAGE = ["FARM_OWNER", "SYS_ADMIN"]
DENIED_MANAGE = ["FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT"]
ALLOWED_VIEW = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]


def group_id(rows, group: str) -> str:
    return str(rows("SELECT category_id FROM code_category WHERE category_group = %s", (group,))[0]["category_id"])


def detail_id(rows, group: str, code: str) -> str:
    return str(
        rows(
            """SELECT d.detail_id FROM code_detail d JOIN code_category c USING (category_id)
                WHERE c.category_group = %s AND d.detail_code = %s""",
            (group, code),
        )[0]["detail_id"]
    )


def make_category(client, h, track, name: str, group: str | None = None) -> dict:
    body = {"category_group": group or name, "category_code": name, "category_name": "시험 " + name}
    r = client.post(f"{API}/code-categories", json=body, headers=h)
    assert r.status_code == 201, r.text
    track("code_category", "category_id", r.json()["category_id"])
    return r.json()


def make_detail(client, h, track, category_id: str, code: str, name: str = "시험코드", **extra) -> dict:
    r = client.post(
        f"{API}/code-details",
        json={"category_id": category_id, "detail_code": code, "detail_name": name, **extra},
        headers=h,
    )
    assert r.status_code == 201, r.text
    track("code_detail", "detail_id", r.json()["detail_id"])
    return r.json()


def make_crop(client, h, track, code: str, name: str = "시험작물", category: str | None = None, rows=None) -> dict:
    cat = category or detail_id(rows, "CROP_CATEGORY", "GRAIN")
    r = client.post(f"{API}/crops", json={"crop_code": code, "category_detail_id": cat, "name": name}, headers=h)
    assert r.status_code == 201, r.text
    track("crop_master", "crop_id", r.json()["crop_id"])
    return r.json()
