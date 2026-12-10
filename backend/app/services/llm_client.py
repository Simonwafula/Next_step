"""Provider-agnostic chat client (Gemini, Groq, or OpenAI).

Gemini and Groq are reached through their OpenAI-compatible endpoints, so a
single ``openai`` (v1) client serves every provider.

Every provider with a key is used, in order: the primary first, then the
others as fallbacks (Gemini, Groq, OpenAI).  A failed call (network, auth,
quota, region block, empty answer) moves on to the next provider.

Configuration (service environment file):
- ``GEMINI_API_KEY``: Google AI Studio key.
- ``GROQ_API_KEY``: Groq key (https://console.groq.com).
- ``OPENAI_API_KEY``: OpenAI key.
- ``LLM_PROVIDER``: optional primary, ``gemini``, ``groq`` or ``openai``.
- ``LLM_MODEL``: optional model override for the primary provider.
- ``GROQ_MODEL``: Groq model, default ``openai/gpt-oss-120b``.
- ``LLM_TIMEOUT_SECONDS``: request timeout, default 30.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from functools import lru_cache

logger = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
_DEFAULT_MODELS = {
    # Alias that tracks Google's current Flash model (free tier available).
    "gemini": "gemini-flash-latest",
    "groq": "openai/gpt-oss-120b",
    "openai": "gpt-4o-mini",
}
_KEY_ENV = {
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "openai": "OPENAI_API_KEY",
}
_MODEL_ENV = {"groq": "GROQ_MODEL"}
_BASE_URLS = {"gemini": GEMINI_BASE_URL, "groq": GROQ_BASE_URL, "openai": None}
# Order used for the default primary and for fallbacks.
_PROVIDER_ORDER = ("gemini", "groq", "openai")
# Reasoning models spend part of max_tokens on hidden reasoning; give them
# headroom so answers are not empty or truncated.
_REASONING_HEADROOM = {"gemini": 4, "groq": 4}


class LLMUnavailable(RuntimeError):
    """No provider configured, or the provider call failed."""


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    model: str
    api_key: str
    base_url: str | None
    timeout: float


def llm_configs() -> list[LLMConfig]:
    """All providers with a key: the primary first, then fallbacks."""
    available = [p for p in _PROVIDER_ORDER if os.getenv(_KEY_ENV[p])]
    if not available:
        return []
    preferred = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    primary = preferred if preferred in available else available[0]
    ordered = [primary] + [p for p in available if p != primary]
    timeout = float(os.getenv("LLM_TIMEOUT_SECONDS", "30"))
    configs = []
    for provider in ordered:
        model = None
        if provider == primary:
            model = os.getenv("LLM_MODEL")
        if not model and provider in _MODEL_ENV:
            model = os.getenv(_MODEL_ENV[provider])
        configs.append(
            LLMConfig(
                provider=provider,
                model=model or _DEFAULT_MODELS[provider],
                api_key=os.getenv(_KEY_ENV[provider]) or "",
                base_url=_BASE_URLS[provider],
                timeout=timeout,
            )
        )
    return configs


def llm_config() -> LLMConfig | None:
    """The primary provider, or None when no key is configured."""
    configs = llm_configs()
    return configs[0] if configs else None


def llm_configured() -> bool:
    return llm_config() is not None


@lru_cache(maxsize=4)
def _client(api_key: str, base_url: str | None, timeout: float):
    from openai import AsyncOpenAI

    return AsyncOpenAI(api_key=api_key, base_url=base_url, timeout=timeout)


async def chat(
    system: str,
    user: str,
    *,
    max_tokens: int = 800,
    temperature: float = 0.7,
) -> str:
    """Return the assistant's text, falling back across providers."""
    configs = llm_configs()
    if not configs:
        raise LLMUnavailable("No LLM provider configured")
    last_error: LLMUnavailable | None = None
    for cfg in configs:
        try:
            return await _chat_once(cfg, system, user, max_tokens, temperature)
        except LLMUnavailable as exc:
            last_error = exc
    assert last_error is not None
    raise last_error


async def _chat_once(
    cfg: LLMConfig, system: str, user: str, max_tokens: int, temperature: float
) -> str:
    budget = max_tokens * _REASONING_HEADROOM.get(cfg.provider, 1)
    try:
        response = await _client(
            cfg.api_key, cfg.base_url, cfg.timeout
        ).chat.completions.create(
            model=cfg.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            max_tokens=budget,
            temperature=temperature,
        )
    except Exception as exc:  # network, auth, quota (free tier 429), ...
        logger.error(
            "LLM call failed (%s/%s): %s", cfg.provider, cfg.model, type(exc).__name__
        )
        raise LLMUnavailable(str(type(exc).__name__)) from exc
    content = (
        (response.choices[0].message.content or "").strip() if response.choices else ""
    )
    if not content:
        logger.error("LLM returned empty content (%s/%s)", cfg.provider, cfg.model)
        raise LLMUnavailable("Empty response")
    return content
