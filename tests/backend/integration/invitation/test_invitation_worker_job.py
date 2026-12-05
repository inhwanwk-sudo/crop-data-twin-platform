"""Worker job ``invitation_expiry_sweep`` (WO-106b; ADR-0072, ADR-0083): registry, advisory lock, commit, same result
as the lazy judgement. Real PostgreSQL in a throwaway schema."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta

from inv_tcmark import login, tc
from sqlalchemy import text


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-11-IT")
def test_registered_job_expires_only_due_invitations_and_commits(tc, engine, clock, client, farm, owner, invitee, send,
                                                                 rows):
    from app.worker import jobs
    from app.worker.runner import run_job

    fid = farm["farm_business_id"]
    old = send(login(client, owner), fid, invitee()).json()["invitation_id"]
    # shift the stored times so "old" is past its 6 days in real time and "fresh" is not
    rows("UPDATE farm_business_invitation SET invited_at = %s, expires_at = %s WHERE invitation_id = %s",
         (datetime.now(UTC) - timedelta(days=7), datetime.now(UTC) - timedelta(days=1), old))
    fresh = send(login(client, owner), fid, invitee()).json()["invitation_id"]
    rows("UPDATE farm_business_invitation SET expires_at = %s WHERE invitation_id = %s",
         (datetime.now(UTC) + timedelta(days=2), fresh))
    job = jobs.build_registry().get("invitation_expiry_sweep")
    assert run_job(engine, job) is True
    got = {r["invitation_id"]: r["status"] for r in rows(
        "SELECT invitation_id, status FROM farm_business_invitation WHERE farm_business_id = %s", (fid,))}
    assert got[old] == "EXPIRED" and got[fresh] == "PENDING"  # committed by the worker transaction


# @trace FR-AUTH-11
@tc("TC-FR-AUTH-11-11-IT")
def test_job_is_skipped_while_another_worker_holds_the_lock(tc, engine):
    from app.worker import jobs
    from app.worker.locking import lock_key, run_locked

    ran: list[int] = []
    job = jobs.build_registry(invitation_expire_fn=lambda conn: ran.append(1) or 0).get("invitation_expiry_sweep")

    def while_held(conn) -> None:
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as other:
            # the same key is held by the outer run: a second try must not get it
            assert other.execute(text("SELECT pg_try_advisory_lock(:k)"), {"k": lock_key(job.name)}).scalar() is False

    assert run_locked(engine, job.name, while_held) is True
    assert ran == []
