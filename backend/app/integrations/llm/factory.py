"""Choose the adapter from the environment (ADR-0158 #1, #2 and the 2026-11-30 conservative defaults).

* ``OPENROUTER_API_KEY``, ``AI_ADVICE_MODEL`` and ``AI_ADVICE_FALLBACK_MODEL`` must ALL be set
(non-blank), otherwise the
  application is in stub mode: no external call, "AI 조언을 받을 수 없습니다".
* Even when all three are set, real calls stay locked while the data-collection opt-out is unverified.
Model names are never defaulted here: they come from the environment only.
"""
from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

from app.integrations.llm import openrouter
from app.integrations.llm.base import LlmClient
from app.integrations.llm.fallback import FallbackLlmClient
from app.integrations.llm.openrouter import OpenRouterClient
from app.integrations.llm.stub import UnavailableLlmClient

ENV_API_KEY = "OPENROUTER_API_KEY"
ENV_MODEL = "AI_ADVICE_MODEL"
ENV_FALLBACK_MODEL = "AI_ADVICE_FALLBACK_MODEL"
ENV_NAMES = (ENV_API_KEY, ENV_MODEL, ENV_FALLBACK_MODEL)


def build_llm_client(env: Mapping[str, str]) -> LlmClient:
    values = {name: (env.get(name) or "").strip() for name in ENV_NAMES}
    if not all(values.values()):
        return UnavailableLlmClient("not_configured")
    if not openrouter.DATA_COLLECTION_OPT_OUT_VERIFIED:
        return UnavailableLlmClient("real_calls_locked")
    return FallbackLlmClient(
        OpenRouterClient(values[ENV_API_KEY], values[ENV_MODEL]),
        OpenRouterClient(values[ENV_API_KEY], values[ENV_FALLBACK_MODEL]),
    )


def get_llm_client(state: Any) -> LlmClient:
    """The client of this application: ``state.llm_client`` when set (tests put a stub there), otherwise built once from
    the process environment."""
    client: LlmClient | None = getattr(state, "llm_client", None)
    if client is None:
        client = build_llm_client(os.environ)
        state.llm_client = client
    return client
