"""Stub adapters: the test double and the "not configured" client (WO-403, ADR-0158 test rule and stub mode).

``StubLlmClient`` answers from a list of canned replies and records every request body it receives, so a test can
assert on exactly what would have left the server. It never touches the network. ``UnavailableLlmClient`` is what the
application uses while the settings are missing (or real calls are still locked): it answers "unavailable" without
any external call.
"""
from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence
from typing import Any

from app.integrations.llm.base import UNAVAILABLE, LlmError, LlmResult

DEFAULT_REPLY = (
    '{"summary": "증상을 보면 병해충 가능성을 의심해 볼 수 있습니다.", "probable_causes": ["환경 요인"], '
    '"checks": ["현장에서 증상을 다시 확인하세요"], "confidence": "LOW"}'
)


class StubLlmClient:
    """Replies in order (the last one repeats); a ``LlmError`` in the list is raised instead of returned."""

    def __init__(
        self, replies: Sequence[str | LlmError] | None = None, *, model_id: str = "stub", cost_usd: float = 0.0
    ) -> None:
        self._replies: list[str | LlmError] = list(replies) if replies else [DEFAULT_REPLY]
        self._next = 0
        self.model_id = model_id
        self.cost_usd = cost_usd
        self.requests: list[dict[str, Any]] = []

    @property
    def calls(self) -> int:
        return len(self.requests)

    def set_replies(self, replies: Sequence[str | LlmError]) -> None:
        self._replies = list(replies)
        self._next = 0

    def complete(self, payload: Mapping[str, Any]) -> LlmResult:
        self.requests.append(copy.deepcopy(dict(payload)))
        reply = self._replies[min(self._next, len(self._replies) - 1)]
        self._next += 1
        if isinstance(reply, LlmError):
            raise reply
        return LlmResult(text=reply, model_id=self.model_id, prompt_tokens=10, completion_tokens=20,
                         cost_usd=self.cost_usd)


class UnavailableLlmClient:
    """Stub mode: no external call is ever made."""

    def __init__(self, reason: str = "not_configured") -> None:
        self.reason = reason

    def complete(self, payload: Mapping[str, Any]) -> LlmResult:
        raise LlmError(UNAVAILABLE, f"LLM is not available ({self.reason})")
