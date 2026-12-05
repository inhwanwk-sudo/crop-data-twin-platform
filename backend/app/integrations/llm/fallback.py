"""Primary model with exactly one retry on the fallback model (ADR-0158 #5). No other provider is ever tried."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from app.integrations.llm.base import UNAVAILABLE, LlmClient, LlmError, LlmResult


class FallbackLlmClient:
    def __init__(self, primary: LlmClient, fallback: LlmClient) -> None:
        self.primary = primary
        self.fallback = fallback

    def complete(self, payload: Mapping[str, Any]) -> LlmResult:
        try:
            return self.primary.complete(payload)
        except LlmError:
            pass  # error or timeout of the main model: one retry on the fallback model
        try:
            return self.fallback.complete(payload)
        except LlmError:
            raise LlmError(UNAVAILABLE, "the main and the fallback model both failed") from None
