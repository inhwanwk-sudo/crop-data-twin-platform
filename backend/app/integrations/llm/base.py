"""Types shared by every LLM adapter (WO-403, ADR-0158).

The adapters never see a farm record: ``complete`` takes the already masked, already checked request body built by
``app.modules.pest_ai`` and returns the model's text. Failures are one exception type with a ``kind`` so the caller
can degrade (the pest record is saved regardless) without knowing which adapter ran.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

LLM_TIMEOUT_SECONDS = 20.0  # ADR-0158 #6

TIMEOUT = "TIMEOUT"  # the provider did not answer in time
PROVIDER = "PROVIDER"  # the provider answered with an error or an unusable body
UNAVAILABLE = "UNAVAILABLE"  # no provider is configured / both models failed


class LlmError(Exception):
    """A call that produced no usable answer. ``kind`` is TIMEOUT, PROVIDER or UNAVAILABLE. The message never carries
    a key, a request body or a provider response body."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind
        self.message = message


@dataclass(frozen=True)
class LlmResult:
    text: str
    model_id: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    cost_usd: float | None = None


class LlmClient(Protocol):
    def complete(self, payload: Mapping[str, Any]) -> LlmResult:
        """Send the masked ``payload`` and return the model text. Raise ``LlmError`` on failure."""
        ...
