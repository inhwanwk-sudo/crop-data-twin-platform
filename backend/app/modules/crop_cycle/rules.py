"""Pure rules of the crop-cycle module (WO-201): id composition, sequence numbering, overlap and the state table.

No database and no framework here, so the rules are unit-tested on their own.

* ``crop_cycle_id`` = ``{year}-{field_code}-{crop_code}-{variety_code}-{cultivation_type}-{seq 4 digits}``
  (ADR-0006/0050); no component may contain a hyphen (ADR-0159, DDL 20 ``chk_crop_cycle_id_format``).
* The sequence is the next number of the whole id prefix; a cancelled cycle keeps its number (FR-CYCLE-02).
* Overlap (FR-CYCLE-05, assumptions in RESULT-WO-201 section 5): periods are half-open ``[start, end)``; cycles whose
  periods overlap may use at most the scope's area together; a missing area counts as the whole scope; a period with an
  unknown date cannot be judged and is never an overlap.
* State table (ADR-0010, FR-CYCLE-03): forward flow PLANNED -> IN_PROGRESS -> HARVESTED -> SETTLED -> CLOSED; a cycle
  not yet harvested may be CANCELLED or FAILED; CLOSED, CANCELLED and FAILED are final (kept for good, FR-CYCLE-06).
"""
from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

STATUSES: tuple[str, ...] = ("PLANNED", "IN_PROGRESS", "HARVESTED", "SETTLED", "CLOSED", "CANCELLED", "FAILED")

ALLOWED_TRANSITIONS: Mapping[str, frozenset[str]] = {
    "PLANNED": frozenset({"IN_PROGRESS", "CANCELLED", "FAILED"}),
    "IN_PROGRESS": frozenset({"HARVESTED", "CANCELLED", "FAILED"}),
    "HARVESTED": frozenset({"SETTLED"}),
    "SETTLED": frozenset({"CLOSED"}),
    "CLOSED": frozenset(),
    "CANCELLED": frozenset(),
    "FAILED": frozenset(),
}
CANCELLABLE_FROM: tuple[str, ...] = tuple(s for s, to in ALLOWED_TRANSITIONS.items() if "CANCELLED" in to)
TARGET_EDITABLE_STATUSES: frozenset[str] = frozenset({"PLANNED"})  # "계획 확정 전까지" (FR-CYCLE-07, ADR-0042)
NON_OCCUPYING_STATUSES: tuple[str, ...] = ("CANCELLED", "FAILED")  # these release the field/plot for a new cycle

MAX_SEQ = 9999
_SEQ_RE = re.compile(r"-([0-9]{4})$")


class SequenceExhausted(Exception):
    """Every number 0001..9999 of one id prefix is used."""


def is_allowed(from_status: str, to_status: str) -> bool:
    return to_status in ALLOWED_TRANSITIONS.get(from_status, frozenset())


# ---- crop_cycle_id --------------------------------------------------------------------------------------------------

def hyphen_components(**components: str) -> list[str]:
    """Names of the components that contain a hyphen (the id separator), in the given order."""
    return [name for name, value in components.items() if "-" in value]


def compose_crop_cycle_id(
    season_year: int, field_code: str, crop_code: str, variety_code: str, cultivation_type: str, cycle_seq: int
) -> str:
    """Compose the id; a component that would break the format (blank, hyphen) is a ``ValueError``."""
    if not 1000 <= season_year <= 9999:
        raise ValueError("season_year must have four digits")
    if not 1 <= cycle_seq <= MAX_SEQ:
        raise ValueError("cycle_seq must be 1..9999")
    parts = {"field_code": field_code, "crop_code": crop_code, "variety_code": variety_code,
             "cultivation_type": cultivation_type}
    for name, value in parts.items():
        if not value or not value.strip():
            raise ValueError(f"{name} must not be blank")
        if "-" in value:
            raise ValueError(f"{name} must not contain a hyphen")
    return f"{season_year:04d}-{field_code}-{crop_code}-{variety_code}-{cultivation_type}-{cycle_seq:04d}"


def seq_of(crop_cycle_id: str) -> int | None:
    m = _SEQ_RE.search(crop_cycle_id)
    return int(m.group(1)) if m else None


def next_cycle_seq(existing: Iterable[int]) -> int:
    """Next number = highest used + 1 (cancelled cycles stay in ``existing``; gaps are not refilled)."""
    top = max(existing, default=0)
    if top >= MAX_SEQ:
        raise SequenceExhausted(f"sequence {MAX_SEQ} of this combination is already used")
    return top + 1


# ---- overlap (FR-CYCLE-05) ------------------------------------------------------------------------------------------

def periods_overlap(a_start: date | None, a_end: date | None, b_start: date | None, b_end: date | None) -> bool:
    """Half-open ``[start, end)``: ``end == other.start`` does not overlap, one shared day does. Unknown -> False."""
    if a_start is None or a_end is None or b_start is None or b_end is None:
        return False
    return a_start < b_end and b_start < a_end


@dataclass(frozen=True)
class Occupancy:
    start: date | None
    end: date | None
    area: Decimal | None  # None = the whole scope


@dataclass(frozen=True)
class Conflict:
    overlapping: int  # number of cycles whose period overlaps
    total_area: Decimal | None  # new + overlapping areas (None when the capacity is unknown)
    capacity: Decimal | None


def exceeds_capacity(area: Decimal, capacity: Decimal | None) -> bool:
    return capacity is not None and area > capacity


def find_conflict(new: Occupancy, others: Sequence[Occupancy], capacity: Decimal | None) -> Conflict | None:
    """``None`` when the new cycle fits next to ``others`` (same scope, already without cancelled/failed ones)."""
    overlapping = [o for o in others if periods_overlap(new.start, new.end, o.start, o.end)]
    if not overlapping:
        return None
    if capacity is None:  # nothing to measure the areas against: an overlapping period alone is a conflict
        return Conflict(len(overlapping), None, None)
    total = sum(((o.area if o.area is not None else capacity) for o in overlapping),
                new.area if new.area is not None else capacity)
    return Conflict(len(overlapping), total, capacity) if total > capacity else None
