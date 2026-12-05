"""The `trace` marker is registered (no PytestUnknownMarkWarning). WO-002 foundation test; no TC ids."""
from __future__ import annotations

import pytest


def test_trace_marker_is_registered(pytestconfig: pytest.Config):
    markers = pytestconfig.getini("markers")
    assert any(m.startswith("trace") for m in markers)
