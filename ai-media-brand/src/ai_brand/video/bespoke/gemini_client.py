"""Resilient shared Google Gemini client with model fallback & exponential backoff."""

from __future__ import annotations

import random
import time
from typing import Any, Sequence

from google import genai
from google.genai import types

DEFAULT_MODEL_CHAIN: tuple[str, ...] = (
    "gemini-2.5-flash",
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-flash-lite",
)


def build_model_chain(primary_model: str | None = None) -> list[str]:
    """Return deduplicated model fallback chain with primary_model first."""
    chain: list[str] = []
    if primary_model and primary_model.strip():
        chain.append(primary_model.strip())
    for m in DEFAULT_MODEL_CHAIN:
        if m not in chain:
            chain.append(m)
    return chain


def _is_retryable_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        tok in msg
        for tok in (
            "429",
            "503",
            "504",
            "500",
            "resource_exhausted",
            "unavailable",
            "deadline",
            "timed out",
            "timeout",
            "overloaded",
            "high demand",
            "rate limit",
        )
    )


def generate_content_with_backoff(
    api_key: str,
    contents: Any,
    primary_model: str = "gemini-2.5-flash",
    config: types.GenerateContentConfig | None = None,
    timeout_ms: int = 90000,
    max_attempts_per_model: int = 2,
    base_backoff_sec: float = 2.0,
) -> tuple[types.GenerateContentResponse, str]:
    """Call Gemini with exponential backoff across a free-tier-safe fallback chain."""
    if not api_key.strip():
        raise ValueError("GEMINI_API_KEY is empty. Add it to ai-media-brand/.env")

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )
    models = build_model_chain(primary_model)
    last_exc: Exception | None = None

    for model_name in models:
        for attempt in range(max_attempts_per_model):
            try:
                resp = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=config,
                )
                return resp, model_name
            except Exception as exc:
                last_exc = exc
                if not _is_retryable_error(exc):
                    # Try next model in case the model name itself isn't supported/available
                    break
                if attempt < max_attempts_per_model - 1:
                    sleep_s = base_backoff_sec * (2 ** attempt) + random.uniform(0.1, 0.8)
                    time.sleep(sleep_s)

    raise RuntimeError(f"All Gemini models failed ({', '.join(models)}): {last_exc}")


def extract_code_block(text: str, lang: str = "html") -> str:
    """Strip markdown fences cleanly when Gemini wraps generated code."""
    s = (text or "").strip()
    if s.startswith("```"):
        lines = s.splitlines()
        # drop opening ```<lang>
        if lines:
            lines = lines[1:]
        # drop trailing ```
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        s = "\n".join(lines).strip()
    if lang == "html" and "<!DOCTYPE" not in s and "<html" not in s:
        idx = s.lower().find("<!doctype")
        if idx >= 0:
            s = s[idx:]
    return s


def pick_existing_fallback_models(candidates: Sequence[str]) -> list[str]:
    return [c.strip() for c in candidates if c and c.strip()]
