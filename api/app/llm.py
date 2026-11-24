"""Thin LLM wrapper (Gemini, REST), shared by Phase 4 and Phase 6.

Rules:
- Nobody else talks to Gemini. Everyone calls complete_json / complete_text.
- To change provider, rewrite only _call() below; the public API stays identical.
- Every failure ends as LLMError, so callers never depend on HTTP/SDK exceptions.

.env:
    GEMINI_API_KEY=...
    LLM_MODEL=gemini-3.8-flash
    LLM_FALLBACK_MODELS=          (optional, other models, comma separated)
"""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request

logger = logging.getLogger(__name__)

API_ROOT = "https://generativelanguage.googleapis.com/v1beta"
DEFAULT_MODEL = "gemini-3.8-flash"
TIMEOUT_SECONDS = 45
RETRY_DELAYS = (3, 8)  # waits between attempts -> up to 3 attempts per model
RETRYABLE_CODES = {429, 500, 503, 504}


class LLMError(Exception):
    """Any failure talking to the LLM (network, quota, auth, empty or blocked answer)."""


class _HttpError(Exception):
    def __init__(self, code: int, body: str):
        super().__init__(f"HTTP {code}: {body}")
        self.code = code


def _redact_secrets(text: str) -> str:
    redacted = text
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if api_key:
        redacted = redacted.replace(api_key, "[REDACTED]")
    redacted = redacted.replace(API_ROOT, "[REDACTED_URL]")
    redacted = redacted.replace(
        "https://generativelanguage.googleapis.com",
        "[REDACTED_URL]",
    )
    return redacted


def _models() -> list[str]:
    main = os.environ.get("LLM_MODEL", DEFAULT_MODEL)
    extra = os.environ.get("LLM_FALLBACK_MODELS", "")
    return [main, *[m.strip() for m in extra.split(",") if m.strip()]]


def _call(system: str, user: str, *, model: str, temperature: float, json_mode: bool) -> str:
    """The only function that knows about Gemini. Replace it to swap provider."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise LLMError("GEMINI_API_KEY is not set")

    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": user}]}],
        "generationConfig": {
            "temperature": temperature,
            "responseMimeType": "application/json" if json_mode else "text/plain",
        },
    }
    req = urllib.request.Request(
        f"{API_ROOT}/models/{model}:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:300]
        raise _HttpError(e.code, _redact_secrets(body)) from e

    try:
        parts = data["candidates"][0]["content"]["parts"]
        if not isinstance(parts, list) or not parts:
            if isinstance(parts, list) and not parts:
                raise LLMError("empty response from the model")
            raise LLMError(
                "unexpected response: " + _redact_secrets(str(data)[:200])
            )
        if any(not isinstance(part, dict) or "text" not in part for part in parts):
            raise LLMError(
                "unexpected response: " + _redact_secrets(str(data)[:200])
            )
        text = "".join(p.get("text", "") for p in parts)
    except (KeyError, IndexError, TypeError) as e:  # blocked or malformed answer
        raise LLMError(
            "unexpected response: " + _redact_secrets(str(data)[:200])
        ) from e
    if not text.strip():
        raise LLMError("empty response from the model")
    return text.strip()


def _call_with_retry(system: str, user: str, *, temperature: float, json_mode: bool) -> str:
    """Retry transient errors (429/5xx/timeout) with a delay, then try the next model."""
    errors: list[str] = []
    for model in _models():
        for delay in (*RETRY_DELAYS, None):  # None = last attempt, no wait afterwards
            try:
                return _call(system, user, model=model, temperature=temperature, json_mode=json_mode)
            except Exception as e:
                code = getattr(e, "code", None)
                safe_error = _redact_secrets(str(e)[:200])
                logger.warning("LLM error on %s (code=%s): %s", model, code, safe_error)
                retryable = not isinstance(e, LLMError) and (code is None or code in RETRYABLE_CODES)
                if not retryable or delay is None:
                    errors.append(f"{model}: {_redact_secrets(str(e)[:150])}")
                    break  # next model
                time.sleep(delay)
    raise LLMError("LLM call failed -> " + " || ".join(errors))


def complete_json(system: str, user: str) -> str:
    """Return the model's answer as a JSON *string* (temperature 0).

    The caller parses and validates it (Pydantic). The 'retry once on invalid JSON'
    policy stays in the Phase 4 code (judge.py)."""
    return _call_with_retry(system, user, temperature=0.0, json_mode=True)


def complete_text(system: str, user: str, temperature: float = 0.2) -> str:
    """Return free text (used by Phase 6 report generation)."""
    return _call_with_retry(system, user, temperature=temperature, json_mode=False)