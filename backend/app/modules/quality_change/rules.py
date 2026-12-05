"""Pure rules of the grade-change flow (FR-QUAL-04; ADR-0056). No I/O."""
from __future__ import annotations

PENDING = "PENDING"


def can_decide(approval_status: str) -> bool:
    """Only a PENDING request can be approved or rejected; APPROVED and REJECTED are final."""
    return approval_status == PENDING
