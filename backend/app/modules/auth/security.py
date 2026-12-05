"""Password hashing, refresh-token material and access-token (JWT) helpers (ADR-0081).

No secret value lives here: the signing key is passed in by the caller (environment variable JWT_SECRET_KEY).
"""
from __future__ import annotations

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.errors import AUTH_REQUIRED, TOKEN_EXPIRED, AppError

ACCESS_TOKEN_SECONDS = 15 * 60
REFRESH_TOKEN_DAYS = 14
MIN_PASSWORD_LENGTH = 8
ALGORITHM = "HS256"

# Argon2id, memory 64 MiB, 3 iterations, parallelism 1 (ADR-0081 #4)
_hasher = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=1)
_dummy_hash: str | None = None


def hash_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(f"password must be at least {MIN_PASSWORD_LENGTH} characters")
    return _hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(stored_hash, password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def burn_password_check(password: str) -> None:
    """Spend the same time as a real verification (unknown user / inactive user) to avoid a timing oracle."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _hasher.hash(secrets.token_urlsafe(16))
    verify_password(_dummy_hash, password)


def new_refresh_token() -> str:
    return secrets.token_urlsafe(32)  # 256 random bits, 43 URL-safe characters


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class AccessToken:
    token: str
    jti: str


def issue_access_token(secret: str, app_user_id: uuid.UUID | str, now: datetime) -> AccessToken:
    """Claims are exactly sub, exp, iat, jti: no role or farm scope (ADR-0081 #1, ADR-0041)."""
    iat = int(now.timestamp())
    jti = uuid.uuid4().hex
    claims = {"sub": str(app_user_id), "iat": iat, "exp": iat + ACCESS_TOKEN_SECONDS, "jti": jti}
    return AccessToken(token=jwt.encode(claims, secret, algorithm=ALGORITHM), jti=jti)


def decode_access_token(secret: str, token: str, now: datetime) -> dict[str, Any]:
    """Verify signature and claims against the injected clock.

    Missing/malformed/forged token -> 401 AUTH_REQUIRED; well-formed, correctly signed but past ``exp`` ->
    401 TOKEN_EXPIRED (ADR-0160).
    """
    try:
        claims: dict[str, Any] = jwt.decode(
            token,
            secret,
            algorithms=[ALGORITHM],
            options={
                "require": ["exp", "iat", "sub", "jti"],
                "verify_exp": False,  # checked below against the injected clock
                "verify_iat": False,
                "verify_nbf": False,
            },
        )
    except jwt.InvalidTokenError as exc:
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다") from exc
    exp, sub = claims.get("exp"), claims.get("sub")
    if isinstance(exp, bool) or not isinstance(exp, int | float) or not isinstance(sub, str):
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다")
    if now.timestamp() >= exp:
        raise AppError(TOKEN_EXPIRED, "액세스 토큰이 만료되었습니다")
    try:
        uuid.UUID(sub)
    except ValueError as exc:
        raise AppError(AUTH_REQUIRED, "인증이 필요합니다") from exc
    return claims
