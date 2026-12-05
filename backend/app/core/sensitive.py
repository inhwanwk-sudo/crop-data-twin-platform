"""Removal of sensitive fields at response serialization (WO-004; FR-AUTH-04, ADR-0041, NFR-20).

FR-AUTH-04: a FIELD_WORKER must not receive sales unit price, payment amount or profit fields. The rule works on the
response body (the keys are removed, not blanked), so a client can never read them from a response it was allowed to
call. The name sets below are the minimum named by FR-AUTH-04 and the DDL columns (``sales_log.unit_price_amount``,
``payment_log.paid_amount``, ``profit_summary.net_profit_amount`` and the spec's ``profit_rate_pct``). They are not
extended here; an endpoint that exposes other money fields for FIELD_WORKER passes its own ``fields`` and the
authoritative list is reported as an open design point (RESULT-WO-004).
"""
from __future__ import annotations

import functools
import inspect
from collections.abc import Callable, Iterable
from typing import Any

from pydantic import BaseModel

SALES_UNIT_PRICE_FIELDS: frozenset[str] = frozenset({"unit_price_amount"})
PAYMENT_AMOUNT_FIELDS: frozenset[str] = frozenset({"paid_amount"})
PROFIT_FIELDS: frozenset[str] = frozenset({"net_profit_amount", "profit_rate_pct"})
FIELD_WORKER_HIDDEN_FIELDS: frozenset[str] = SALES_UNIT_PRICE_FIELDS | PAYMENT_AMOUNT_FIELDS | PROFIT_FIELDS

_FIELD_WORKER = "FIELD_WORKER"


# @trace FR-AUTH-04
def must_hide_sensitive(roles: Iterable[str]) -> bool:
    """True when the effective (permission-granting) roles are only FIELD_WORKER. Unknown/empty roles fail closed."""
    role_set = set(roles)
    return role_set <= {_FIELD_WORKER}


def strip_fields(data: Any, fields: Iterable[str]) -> Any:
    """Return a copy of ``data`` (dicts/lists, any depth) without the keys in ``fields``. The input is not mutated."""
    names = frozenset(fields)

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            return {k: walk(v) for k, v in node.items() if k not in names}
        if isinstance(node, list):
            return [walk(v) for v in node]
        if isinstance(node, tuple):
            return tuple(walk(v) for v in node)
        return node

    return walk(data)


# @trace FR-AUTH-04
def filter_sensitive(roles: Iterable[str], data: Any, fields: Iterable[str] = FIELD_WORKER_HIDDEN_FIELDS) -> Any:
    """Strip ``fields`` from ``data`` when the effective roles are FIELD_WORKER only; otherwise return it as is."""
    return strip_fields(data, fields) if must_hide_sensitive(roles) else data


def sensitive_response(
    fields: Iterable[str] = FIELD_WORKER_HIDDEN_FIELDS,
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Endpoint decorator that makes the FIELD_WORKER filter automatic (QA-D-006, FR-AUTH-04).

    Put it BELOW the route decorator and give the endpoint an ``AuthzContext`` parameter (from
    ``Depends(require_permission(...))``). The returned dict / list / pydantic model is filtered with
    ``ctx.sensitive_roles`` (per-farm, most restrictive on farm-agnostic calls) before FastAPI serializes it::

        @router.get("/sales")
        @sensitive_response()
        def list_sales(ctx: AuthzContext = Depends(require_permission("SALES_VIEW", farm_required=True))): ...

    Fails closed: no ``AuthzContext`` among the arguments, or a return value that cannot be filtered (anything but
    dict/list/tuple/pydantic model/None), raises ``RuntimeError`` (500) instead of leaking. A ``response_model`` must
    declare the sensitive fields optional because they are removed, not blanked. Sales, settlement and profit
    endpoints MUST use it (or call ``filter_sensitive`` explicitly) and carry a FIELD_WORKER response test.
    """
    names = frozenset(fields)

    def apply(kwargs: dict[str, Any], result: Any) -> Any:
        from app.core.permissions import AuthzContext

        ctx = next((v for v in kwargs.values() if isinstance(v, AuthzContext)), None)
        if ctx is None:
            raise RuntimeError("sensitive_response: endpoint received no AuthzContext (add the permission dependency)")
        if isinstance(result, BaseModel):
            result = result.model_dump(mode="json")
        elif result is not None and not isinstance(result, dict | list | tuple):
            raise RuntimeError("sensitive_response: unsupported return type; return dict/list/model")
        return filter_sensitive(ctx.sensitive_roles, result, names)

    def decorate(func: Callable[..., Any]) -> Callable[..., Any]:
        if inspect.iscoroutinefunction(func):

            @functools.wraps(func)
            async def async_wrapper(*args: Any, **kwargs: Any) -> Any:
                return apply(kwargs, await func(*args, **kwargs))

            return async_wrapper

        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            return apply(kwargs, func(*args, **kwargs))

        return wrapper

    return decorate
