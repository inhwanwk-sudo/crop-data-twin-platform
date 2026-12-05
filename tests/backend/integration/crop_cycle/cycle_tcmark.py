"""Test helpers of the crop-cycle tests (WO-201): TC-IDs in the pytest name plus trace marks (CONVENTION section 2)."""
from __future__ import annotations

import re

import pytest

LOC = {
    "type": "Polygon",
    "coordinates": [[[126.40, 34.99], [126.401, 34.99], [126.401, 34.991], [126.40, 34.991], [126.40, 34.99]]],
}
API = "/api/v1/crop-cycles"
ID_RE = re.compile(r"^[0-9]{4}-[^-]+-[^-]+-[^-]+-[^-]+-[0-9]{4}$")

HAPPY_IDS = ("TC-FR-CYCLE-01-01-IT", "TC-FR-CYCLE-02-01-IT", "TC-FR-CYCLE-04-01-IT", "TC-FR-CYCLE-05-01-IT",
             "TC-FR-CYCLE-07-03-IT", "TC-FR-CYCLE-08-01-IT")
VALID_IDS = ("TC-FR-CYCLE-01-02-IT", "TC-FR-CYCLE-02-02-IT", "TC-FR-CYCLE-04-02-IT", "TC-FR-CYCLE-05-02-IT",
             "TC-FR-CYCLE-07-04-IT", "TC-FR-CYCLE-08-02-IT")
PERM_IDS = ("TC-FR-CYCLE-01-03-IT", "TC-FR-CYCLE-02-03-IT", "TC-FR-CYCLE-04-03-IT", "TC-FR-CYCLE-05-03-IT",
            "TC-FR-CYCLE-08-03-IT")


def tc(*tc_ids: str):
    """``@tc("TC-FR-CYCLE-01-01-IT")`` runs the test once per case id (the id appears in the test name)."""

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
    b = {"name": "테스트 필지", "location": LOC, "area_m2": 10000, "soil_type": "양토", "ownership_type": "OWNED"}
    b.update(over)
    return b


def field_errors(resp) -> set[str]:
    return {fe["field"] for fe in resp.json().get("field_errors", [])}
