"""No two registered routes share an HTTP method and path (QA-D-076, WO-331; hardens FR-EQUIP-02/03 route ownership).

Two handlers on one path leave the later one dead (the first registered wins) and make OpenAPI emit a duplicate
operationId. The check walks the real application with every module router registered. No TC id: a structural guard.

@trace FR-EQUIP-02
"""
from __future__ import annotations

from collections import Counter

from app.main import create_app


def test_no_method_and_path_is_registered_twice(settings):
    app = create_app(settings=settings)
    seen: Counter[tuple[str, str]] = Counter()
    for route in app.routes:
        flatten = getattr(route, "effective_route_contexts", None)
        for item in list(flatten()) if callable(flatten) else [route]:
            path = getattr(item, "path", "")
            for method in getattr(item, "methods", None) or ():
                if path.startswith("/api/") and method not in ("HEAD", "OPTIONS"):
                    seen[(method, path)] += 1
    assert [k for k, n in seen.items() if n > 1] == []
    assert seen[("GET", "/api/v1/equipment/cost-summary")] == 1
