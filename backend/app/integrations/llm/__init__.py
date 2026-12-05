"""LLM adapters (WO-403, ADR-0158): an interface, a stub, a fallback wrapper and the OpenRouter adapter.

Only the server (api) calls a model, with a payload that ``app.modules.pest_ai`` has masked and checked. Without all of
``OPENROUTER_API_KEY``, ``AI_ADVICE_MODEL`` and ``AI_ADVICE_FALLBACK_MODEL`` (and while the opt-out check is open) the
application runs in stub mode and makes no external call.
"""
from app.integrations.llm.base import (
    LLM_TIMEOUT_SECONDS,
    PROVIDER,
    TIMEOUT,
    UNAVAILABLE,
    LlmClient,
    LlmError,
    LlmResult,
)
from app.integrations.llm.factory import build_llm_client, get_llm_client
from app.integrations.llm.fallback import FallbackLlmClient
from app.integrations.llm.openrouter import DATA_COLLECTION_OPT_OUT_VERIFIED, OpenRouterClient
from app.integrations.llm.stub import StubLlmClient, UnavailableLlmClient

__all__ = [
    "DATA_COLLECTION_OPT_OUT_VERIFIED",
    "LLM_TIMEOUT_SECONDS",
    "PROVIDER",
    "TIMEOUT",
    "UNAVAILABLE",
    "FallbackLlmClient",
    "LlmClient",
    "LlmError",
    "LlmResult",
    "OpenRouterClient",
    "StubLlmClient",
    "UnavailableLlmClient",
    "build_llm_client",
    "get_llm_client",
]
