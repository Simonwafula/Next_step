"""Provider-agnostic chat client (Google AI Studio Gemini or OpenAI).

Gemini is reached through Google's OpenAI-compatible endpoint, so a single
``openai`` (v1) client serves both providers.

Configuration (service environment file):
- ``GEMINI_API_KEY``: Google AI Studio key. When set, Gemini is the default.
- ``OPENAI_API_KEY``: used when no Gemini key is set (or LLM_PROVIDER=openai).
- ``LLM_PROVIDER``: optional override, ``gemini`` or ``openai``.
- ``LLM_MODEL``: optional model override (default per provider below).
- ``LLM_TIMEOUT_SECONDS``: request timeout, default 30.
"""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from functools import lru_cache

logger = logging.getLogger(__name__)

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
_DEFAULT_MODELS = {
    # Alias that tracks Google's current Flash model (free tier available).
    "gemini": "gemini-flash-latest",
    "openai": "gpt-4o-mini",
}
_KEY_ENV = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY"}


class LLMUnavailable(RuntimeError):
    """No provider configured, or the provider call failed."""


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    model: str
    api_key: str
    base_url: str | None
    timeout: float


def llm_config() -> LLMConfig | None:
    """Resolve the active provider from the environment, or None."""
    provider = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    if provider not in _KEY_ENV:
        if os.getenv("GEMINI_API_KEY"):
            provider = "gemini"
        elif os.getenv("OPENAI_API_KEY"):
            provider = "openai"
        else:
            return None
    api_key = os.getenv(_KEY_ENV[provider]) or ""
    if not api_key:
        return None
    return LLMConfig(
        provider=provider,
        model=os.getenv("LLM_MODEL") or _DEFAULT_MODELS[provider],
        api_key=api_key,
        base_url=GEMINI_BASE_URL if provider == "gemini" else None,
        timeout=float(os.getenv("LLM_TIMEOUT_SECONDS", "30")),
    )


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
    """Return the assistant's text for a single-turn chat."""
    cfg = llm_config()
    if cfg is None:
        raise LLMUnavailable("No LLM provider configured")
    # Gemini Flash models spend part of the token budget on internal
    # reasoning, so give them headroom to avoid empty/truncated answers.
    budget = max_tokens * 4 if cfg.provider == "gemini" else max_tokens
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
        raise LLMUnavailable("Empty response")
    return content
