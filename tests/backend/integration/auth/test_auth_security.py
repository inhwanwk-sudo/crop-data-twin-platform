"""Password hashing parameters (ADR-0081 #4) — pure unit checks, no database."""
from __future__ import annotations

import pytest
from tcmark import tc


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_argon2id_parameters_and_verify(tc):
    from app.modules.auth.security import hash_password, verify_password

    h = hash_password("correct-horse-battery")
    assert h.startswith("$argon2id$v=19$m=65536,t=3,p=1$")
    assert "correct-horse-battery" not in h
    assert verify_password(h, "correct-horse-battery") is True
    assert verify_password(h, "correct-horse-batterz") is False
    assert verify_password("not-a-hash", "x") is False  # malformed stored hash never raises


# @trace FR-AUTH-13
@tc("TC-FR-AUTH-13-01-IT")
def test_password_minimum_length_8(tc):
    from app.modules.auth.security import hash_password

    with pytest.raises(ValueError):
        hash_password("short7!")
    assert hash_password("exactly8")
