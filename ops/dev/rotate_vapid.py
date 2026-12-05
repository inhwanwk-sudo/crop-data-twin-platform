"""Rotate the DEVELOPMENT web-push (VAPID) key pair in the git-ignored .env without printing any key value.

Usage (run it yourself in a terminal, from the repository root):
    python ops/dev/rotate_vapid.py            # replaces VAPID_PUBLIC_KEY / VAPID_PRIVATE_KEY in .env
    python ops/dev/rotate_vapid.py --dry-run  # only reports whether both lines were found

What it does
- Generates a new P-256 key pair with py-vapid (the library the backend already uses).
- Rewrites ONLY the two lines ``VAPID_PUBLIC_KEY=`` and ``VAPID_PRIVATE_KEY=`` in ``.env``; every other line is kept as is.
- Keeps a backup copy ``.env.bak-vapid`` next to .env (also git-ignored; delete it after you checked the app starts).
- Prints only status words (never a key, never a connection string).

After rotating: existing browser push subscriptions of the development database no longer work (re-subscribe on the
push settings screen); the frontend needs no rebuild because the public key is served by ``GET /me/push-config``.
Production keys are NOT created here (deployment step, separate approval).
"""
from __future__ import annotations

import argparse
import base64
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENV = ROOT / ".env"
PUB, PRIV = "VAPID_PUBLIC_KEY", "VAPID_PRIVATE_KEY"


def b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def new_pair() -> tuple[str, str]:
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid

    v = Vapid()
    v.generate_keys()
    priv = v.private_key.private_numbers().private_value.to_bytes(32, "big")
    pub = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return b64url(pub), b64url(priv)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if not ENV.exists():
        print("FAIL: .env not found")
        return 1
    lines = ENV.read_text(encoding="utf-8").splitlines(keepends=True)
    idx = {PUB: None, PRIV: None}
    for i, ln in enumerate(lines):
        for k in idx:
            if ln.startswith(k + "="):
                idx[k] = i
    print("found lines:", {k: v is not None for k, v in idx.items()})
    if a.dry_run:
        print("dry-run: nothing written")
        return 0
    if idx[PUB] is None or idx[PRIV] is None:
        print("FAIL: both VAPID lines must exist in .env (add empty VAPID_PUBLIC_KEY= and VAPID_PRIVATE_KEY= lines first)")
        return 1
    pub, priv = new_pair()
    shutil.copyfile(ENV, ROOT / ".env.bak-vapid")
    nl = "\r\n" if lines[idx[PUB]].endswith("\r\n") else "\n"
    lines[idx[PUB]] = f"{PUB}={pub}{nl}"
    lines[idx[PRIV]] = f"{PRIV}={priv}{nl}"
    ENV.write_text("".join(lines), encoding="utf-8")
    print("OK: new development VAPID key pair written to .env (values not shown); backup: .env.bak-vapid")
    return 0


if __name__ == "__main__":
    sys.exit(main())
