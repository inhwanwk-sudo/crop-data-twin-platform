"""Auxiliary probe of NFR-09 (outside the catalog: LOCAL-SEC-09): how much of an oversized request body does the SERVER take
before it answers, and does a big body grow its memory?

A real uvicorn process (port 8105, throwaway schema) receives a 60 MiB multipart body over a raw socket, chunk by chunk. The
secure behavior asked for by 'the limit is 10 MB' is that nothing beyond roughly the limit is accepted when the request cannot
succeed (no token), and that memory does not grow with the body. Results are printed for the RESULT table.
"""
from __future__ import annotations

import socket
import time
import uuid

import pytest
from live_server import PORT, LiveServer, peak_working_set_bytes

MiB = 1024 * 1024
BODY = 60 * MiB


@pytest.fixture(scope="module")
def live(qa_schema, jwt_key, tmp_path_factory):
    root = tmp_path_factory.mktemp("live_sec")
    (root / "uploads").mkdir()
    server = LiveServer(qa_schema, jwt_key, root / "uploads", root / "server.log")
    server.start()
    yield server
    server.stop()


def _post_big(path: str, token: str | None):
    boundary = "----nfr09" + uuid.uuid4().hex
    head_part = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"channel\"\r\n\r\nPC\r\n"
                 f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"a.jpg\"\r\n"
                 f"Content-Type: image/jpeg\r\n\r\n").encode()
    tail_part = f"\r\n--{boundary}--\r\n".encode()
    total = len(head_part) + BODY + len(tail_part)
    auth = f"Authorization: Bearer {token}\r\n" if token else ""
    head = (f"POST {path} HTTP/1.1\r\nHost: 127.0.0.1:{PORT}\r\nContent-Type: multipart/form-data; boundary={boundary}\r\n"
            f"Content-Length: {total}\r\n{auth}Connection: close\r\n\r\n").encode()
    s = socket.create_connection(("127.0.0.1", PORT), timeout=30)
    s.sendall(head + head_part)
    sent, early, status = 0, None, None
    chunk = b"\xff" * MiB
    started = time.perf_counter()
    try:
        while sent < BODY:
            s.sendall(chunk)
            sent += len(chunk)
            s.settimeout(0.02)
            try:
                data = s.recv(4096)
                if data:
                    early, status = sent, data.split(b" ", 2)[1].decode()
                    break
            except (TimeoutError, socket.timeout):  # noqa: UP041
                pass
            s.settimeout(30)
        if early is None:
            s.sendall(tail_part)
            s.settimeout(60)
            status = s.recv(4096).split(b" ", 2)[1].decode()
    except (ConnectionResetError, BrokenPipeError):
        early = sent
    finally:
        s.close()
    return early, status, sent, time.perf_counter() - started


def test_LOCAL_SEC_09_memory_of_the_server_does_not_grow_with_the_body(live):
    pid = live.proc.pid
    before = peak_working_set_bytes(pid)
    early, status, sent, secs = _post_big(f"/api/v1/work-logs/{uuid.uuid4()}/photos", None)
    after = peak_working_set_bytes(pid)
    growth = (after - before) / MiB
    print(f"LOCAL-SEC-09 body_mib={BODY // MiB} answered_after_mib={early if early is not None else 'full body'} status={status} "
          f"seconds={secs:.1f} server_peak_working_set_growth_mib={growth:.1f}")
    assert before > 0
    assert growth < 40, f"server memory grew by {growth:.0f} MiB for a {BODY // MiB} MiB body"


@pytest.mark.xfail(strict=True, reason="QA-D-099 (Low/Medium, open): FastAPI parses the multipart body before the authentication "
                   "dependency runs, so an unauthenticated client makes the server receive and spool the whole body (written to a "
                   "temporary file) before it answers 401; the 10 MB limit is applied after the full body arrived. A body-size "
                   "cap at the proxy or an ASGI middleware (Content-Length check) closes it. Remove when the server answers "
                   "before taking more than about the limit.")
def test_LOCAL_SEC_09_unauthenticated_oversized_upload_is_refused_without_taking_the_whole_body(live):
    early, status, sent, _secs = _post_big(f"/api/v1/work-logs/{uuid.uuid4()}/photos", None)
    assert early is not None and early <= 12 * MiB, f"server consumed the whole {sent // MiB} MiB body before answering {status}"
