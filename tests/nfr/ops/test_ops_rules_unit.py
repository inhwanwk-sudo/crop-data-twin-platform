"""LOCAL-15 (auxiliary, outside the catalog): the pure rotation and time rules of architecture section 4.

These check the RULE (14 generations, daily 02:00, RPO <= 24 h). They do not prove that a deployment runs the schedule: that
part of ``TC-NFR-15-01(OPS)`` needs the Gate 5 artifacts, so the case itself stays skipped (see test_backup_restore_rehearsal).
"""
from __future__ import annotations

from datetime import datetime, timedelta

import backup_tools as B


def test_LOCAL_15_fourteen_generations_are_kept_and_older_ones_deleted():
    base = datetime(2026, 12, 1, 2, 0)
    days = [base - timedelta(days=i) for i in range(20)]
    gone = B.generations_to_delete(days)
    assert len(gone) == 6 and max(gone) < min(d for d in days if d not in gone)
    assert B.generations_to_delete(days[:14]) == [] and B.generations_to_delete([]) == []
    assert B.generations_to_delete(list(reversed(days)))== gone  # order of the input does not matter


def test_LOCAL_15_schedule_is_once_a_day_at_0200():
    now = datetime(2026, 12, 4, 1, 59)
    assert B.next_run(now) == datetime(2026, 12, 4, 2, 0)
    assert B.next_run(datetime(2026, 12, 4, 2, 0)) == datetime(2026, 12, 5, 2, 0)  # strictly after
    assert B.last_run(datetime(2026, 12, 4, 1, 59)) == datetime(2026, 12, 3, 2, 0)
    runs = []
    t = datetime(2026, 12, 1, 0, 0)
    while t < datetime(2026, 12, 8, 0, 0):
        nxt = B.next_run(t)
        if nxt < datetime(2026, 12, 8, 0, 0):
            runs.append(nxt)
        t = nxt
    assert len(runs) == 7 and all(b - a == timedelta(days=1) for a, b in zip(runs, runs[1:], strict=False))


def test_LOCAL_15_worst_case_loss_never_exceeds_the_24_hour_rpo_for_every_minute_of_the_day():
    start = datetime(2026, 12, 4, 0, 0)
    worst = max(B.worst_case_loss(start + timedelta(minutes=m)) for m in range(24 * 60))
    assert worst <= B.RPO and worst > timedelta(hours=23, minutes=58)  # the bound is tight: it is reached just before 02:00
    assert B.worst_case_loss(datetime(2026, 12, 4, 2, 0)) == timedelta(0)
