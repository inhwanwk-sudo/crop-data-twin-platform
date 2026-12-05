"""Test-name helper for the field tests (WO-107): TC-IDs in the pytest name plus trace marks (CONVENTION section 2)."""
from __future__ import annotations

import re

import pytest

LOC = {
    "type": "Polygon",
    "coordinates": [[[126.40, 34.99], [126.401, 34.99], [126.401, 34.991], [126.40, 34.991], [126.40, 34.99]]],
}


def tc(*tc_ids: str):
    """``@tc("TC-FR-FIELD-01-01-IT")`` runs the test once per case id (the id appears in the test name)."""

    def deco(fn):
        frs = sorted({m.group(1) for t in tc_ids if (m := re.match(r"TC-(FR-[A-Z]+-\d+)-", t))})
        fn = pytest.mark.parametrize("tc", list(tc_ids))(fn)
        return pytest.mark.trace(*tc_ids, *frs)(fn)

    return deco


def login(client, user: dict) -> dict[str, str]:
    r = client.post("/api/v1/auth/login", json={"user_id": user["user_id"], "password": user["plain_password"]})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def field_body(**over) -> dict:
    b = {
        "name": "테스트 필지", "location": LOC, "address": "전남 무안군 현경면", "lot_number": "123-4",
        "area_m2": 3300, "soil_type": "양토", "irrigation_type": "관개수로", "drainage_type": "GOOD",
        "ownership_type": "OWNED",
    }
    b.update(over)
    return b
