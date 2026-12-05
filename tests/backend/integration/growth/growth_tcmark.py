"""Test helpers of the growth tests (WO-401): TC-IDs in the pytest name plus trace marks (CONVENTION section 2)."""
from __future__ import annotations

import io
import re

import pillow_heif
import pytest
from PIL import Image

pillow_heif.register_heif_opener()

API = "/api/v1"
OBS = f"{API}/growth-observations"
STAGES = f"{API}/growth-stages"
CYCLES = f"{API}/crop-cycles"
FILES = f"{API}/files"
ROLES = ["FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN"]
WRITE_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")  # GROWTH_CREATE (DDL 18 seed)
VIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT")  # GROWTH_VIEW (DDL 18 seed)
NO_WRITE_ROLES = ("SALES_MANAGER", "ACCOUNT_MANAGER", "CONSULTANT", "SYS_ADMIN")
NO_VIEW_ROLES = ("SALES_MANAGER", "ACCOUNT_MANAGER", "SYS_ADMIN")


def tc(*tc_ids: str):
    """``@tc("TC-FR-GROW-01-02-IT")`` runs the test once per case id (the id appears in the test name)."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post(f"{API}/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def field_errors(resp) -> set[str]:
    return {fe["field"] for fe in resp.json().get("field_errors", [])}


def error_codes(resp) -> dict[str, str]:
    return {fe["field"]: fe["code"] for fe in resp.json().get("field_errors", [])}


def image_bytes(fmt: str = "JPEG", color=(10, 120, 200), size=(16, 16)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, fmt)
    return buf.getvalue()


def distinct_image(n: int) -> bytes:
    """A different (but tiny) valid JPEG per ``n`` so two uploads never share bytes."""
    return image_bytes(color=(n % 250, (n * 7) % 250, (n * 13) % 250), size=(16 + n % 5, 16))
