"""Helpers of the work-log photo tests (WO-210): TC-IDs in the pytest name plus trace marks (CONVENTION section 2)."""
from __future__ import annotations

import io
import re

import pillow_heif
import pytest
from PIL import Image

pillow_heif.register_heif_opener()

API = "/api/v1/work-logs"
FILES = "/api/v1/files"
NOBODY = "00000000-0000-0000-0000-000000000000"
VIEW_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER", "CONSULTANT")
UPLOAD_ROLES = ("FARM_OWNER", "FARM_MANAGER", "FIELD_WORKER")


def tc(*tc_ids: str):
    """``@tc("TC-FR-WORK-10-01-IT")`` runs the test once per case id (the id appears in the test name)."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def field_errors(resp) -> set[str]:
    return {fe["field"] for fe in resp.json().get("field_errors", [])}


def image_bytes(fmt: str = "JPEG", color=(10, 120, 200), size=(16, 16), exif: bytes | None = None) -> bytes:
    """A generated test image. ``exif`` carries FAKE coordinates only."""
    buf = io.BytesIO()
    im = Image.new("RGB", size, color)
    kwargs = {"exif": exif} if exif else {}
    im.save(buf, fmt, **kwargs)
    return buf.getvalue()


def fake_gps_exif() -> bytes:
    exif = Image.Exif()
    gps = exif.get_ifd(0x8825)
    gps[1], gps[2], gps[3], gps[4] = "N", (11.0, 22.0, 33.0), "E", (44.0, 55.0, 66.0)  # invented, not a real place
    return exif.tobytes()
