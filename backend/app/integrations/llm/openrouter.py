"""OpenRouter adapter (ADR-0158 #1). One model per client; the fallback model is a second client (``fallback.py``).

Real calls are LOCKED: ``DATA_COLLECTION_OPT_OUT_VERIFIED`` stays False until the provider's no-collection / no-training
option has been confirmed against the official OpenRouter documentation (ADR-0158 #7, auto-approval default of
2026-11-30: "if the option cannot be confirmed, real calls are not activated"). The request body below carries the
option as it is remembered (``provider.data_collection = "deny"``), NOT as it was verified; confirm name and behaviour
at Gate 5 before flipping the flag. The key comes from the environment only and never appears in a log, a message or a
``repr``. The request body is never logged.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import httpx

from app.integrations.llm.base import LLM_TIMEOUT_SECONDS, PROVIDER, TIMEOUT, LlmError, LlmResult

DATA_COLLECTION_OPT_OUT_VERIFIED = False  # ADR-0158 #7: flip only after the documentation check (Gate 5)
ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"  # UNVERIFIED here: confirm at Gate 5
DEFAULT_MAX_TOKENS = 600


class OpenRouterClient:
    def __init__(
        self, api_key: str, model: str, *, timeout: float = LLM_TIMEOUT_SECONDS,
        transport: httpx.BaseTransport | None = None, endpoint: str = ENDPOINT,
    ) -> None:
        self._api_key = api_key
        self.model = model
        self.timeout = timeout
        self._transport = transport
        self.endpoint = endpoint

    def __repr__(self) -> str:
        return f"OpenRouterClient(model={self.model!r}, key=***)"

    def _body(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        user = {"request_no": payload.get("request_no"), "data": payload.get("data", {})}
        return {
            "model": self.model,
            "messages": [
                {"role": "system", "content": str(payload.get("system", ""))},
                {"role": "user", "content": json.dumps(user, ensure_ascii=False)},
            ],
            "max_tokens": int(payload.get("max_tokens", DEFAULT_MAX_TOKENS)),
            "provider": {"data_collection": "deny"},  # UNVERIFIED option name, see the module docstring
        }

    def complete(self, payload: Mapping[str, Any]) -> LlmResult:
        headers = {"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"}
        try:
            with httpx.Client(timeout=httpx.Timeout(self.timeout), transport=self._transport) as http:
                response = http.post(self.endpoint, headers=headers, content=json.dumps(self._body(payload)))
        except httpx.TimeoutException:
            raise LlmError(TIMEOUT, "the model did not answer in time") from None
        except httpx.HTTPError:
            raise LlmError(PROVIDER, "the model request failed") from None
        if response.status_code != 200:
            raise LlmError(PROVIDER, f"the provider answered with status {response.status_code}")
        try:
            data = response.json()
            text = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise LlmError(PROVIDER, "the provider answer has no usable content") from None
        if not isinstance(text, str) or not text.strip():
            raise LlmError(PROVIDER, "the provider answer is empty")
        usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
        return LlmResult(
            text=text, model_id=str(data.get("model") or self.model),
            prompt_tokens=_int(usage.get("prompt_tokens")), completion_tokens=_int(usage.get("completion_tokens")),
            cost_usd=_float(usage.get("cost")),
        )


def _int(value: Any) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _float(value: Any) -> float | None:
    return float(value) if isinstance(value, int | float) and not isinstance(value, bool) else None
