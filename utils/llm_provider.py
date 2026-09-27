"""Central LLM provider layer.

Supported providers (exactly two):
    gemini      -> Google Gemini Generative Language REST API  (default)
    openrouter  -> OpenRouter OpenAI-compatible chat completions API

Agents call ``generate_text`` / ``generate_json`` from this module and never
initialise a provider-specific client themselves. Switching provider is a
pure ``.env`` change (``LLM_PROVIDER=gemini`` or ``LLM_PROVIDER=openrouter``).

Secrets are never logged or included in exception messages.
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("llm_provider")

SUPPORTED_PROVIDERS = ("gemini", "openrouter")

DEFAULT_MODELS: dict[str, str] = {
    "gemini": "gemini-2.5-flash",
    "openrouter": "openrouter/free",
}

GEMINI_ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
OPENROUTER_ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"

REQUEST_TIMEOUT_SECONDS = 120
MAX_ATTEMPTS = 2
RETRY_BACKOFF_SECONDS = 2.0


class LLMProviderError(Exception):
    """Raised when the provider is misconfigured or a provider call fails."""

    def __init__(self, message: str, provider: str | None = None,
                 status_code: int | None = None):
        super().__init__(message)
        self.provider = provider
        self.status_code = status_code


def get_provider() -> str:
    """Return the configured provider name, validating it."""
    name = (os.getenv("LLM_PROVIDER") or "gemini").strip().lower()
    if name not in SUPPORTED_PROVIDERS:
        raise LLMProviderError(
            f"Invalid LLM_PROVIDER '{name}'. "
            f"Supported providers: {', '.join(SUPPORTED_PROVIDERS)}.",
            provider=name,
        )
    return name


def get_model(provider: str | None = None) -> str:
    """Return the model name for the active provider.

    Resolution order:
        1. provider specific variable (GEMINI_MODEL / OPENROUTER_MODEL)
        2. generic LLM_MODEL
        3. provider default
    """
    name = provider or get_provider()
    specific = os.getenv(f"{name.upper()}_MODEL")
    if specific and specific.strip():
        return specific.strip()
    generic = os.getenv("LLM_MODEL")
    if generic and generic.strip():
        return generic.strip()
    return DEFAULT_MODELS[name]


def _api_key(provider: str) -> str:
    var = f"{provider.upper()}_API_KEY"
    key = (os.getenv(var) or "").strip()
    if not key:
        raise LLMProviderError(
            f"Missing API key: set {var} in your .env file to use the "
            f"'{provider}' provider.",
            provider=provider,
        )
    return key


def provider_status() -> dict[str, Any]:
    """Non-secret provider status (safe to expose on /api/health)."""
    try:
        provider = get_provider()
        configured = bool((os.getenv(f"{provider.upper()}_API_KEY") or "").strip())
        return {
            "provider": provider,
            "model": get_model(provider),
            "api_key_configured": configured,
            "valid": True,
        }
    except LLMProviderError as exc:
        return {
            "provider": (os.getenv("LLM_PROVIDER") or "").strip().lower() or None,
            "model": None,
            "api_key_configured": False,
            "valid": False,
            "error": str(exc),
        }


# ---------------------------------------------------------------------------
# Provider transports
# ---------------------------------------------------------------------------

def _call_gemini(prompt: str, system: str | None, temperature: float,
                 max_tokens: int | None) -> str:
    provider = "gemini"
    key = _api_key(provider)
    model = get_model(provider)

    body: dict[str, Any] = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if max_tokens:
        body["generationConfig"]["maxOutputTokens"] = int(max_tokens)

    response = requests.post(
        GEMINI_ENDPOINT.format(model=model),
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
        json=body,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    if response.status_code != 200:
        raise LLMProviderError(
            _describe_http_error(provider, response),
            provider=provider,
            status_code=response.status_code,
        )

    data = response.json()
    candidates = data.get("candidates") or []
    if not candidates:
        raise LLMProviderError(
            "Gemini returned no candidates (possibly blocked or empty response).",
            provider=provider,
            status_code=response.status_code,
        )
    parts = (candidates[0].get("content") or {}).get("parts") or []
    text = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
    if not text.strip():
        raise LLMProviderError(
            "Gemini returned an empty response.", provider=provider,
            status_code=response.status_code,
        )
    return text.strip()


def _call_openrouter(prompt: str, system: str | None, temperature: float,
                     max_tokens: int | None) -> str:
    provider = "openrouter"
    key = _api_key(provider)
    model = get_model(provider)

    messages = []
    if system:
        messages.append({"role": "system", "content": system})
    messages.append({"role": "user", "content": prompt})

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if max_tokens:
        payload["max_tokens"] = int(max_tokens)

    response = requests.post(
        OPENROUTER_ENDPOINT,
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "X-Title": "Agentic Transformation Middleware",
        },
        json=payload,
        timeout=REQUEST_TIMEOUT_SECONDS,
    )
    if response.status_code != 200:
        raise LLMProviderError(
            _describe_http_error(provider, response),
            provider=provider,
            status_code=response.status_code,
        )

    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise LLMProviderError(
            "OpenRouter returned no choices.", provider=provider,
            status_code=response.status_code,
        )
    text = (choices[0].get("message") or {}).get("content") or ""
    if isinstance(text, list):  # some models return content parts
        text = "".join(
            part.get("text", "") for part in text if isinstance(part, dict)
        )
    if not str(text).strip():
        raise LLMProviderError(
            "OpenRouter returned an empty response.", provider=provider,
            status_code=response.status_code,
        )
    return str(text).strip()


def _describe_http_error(provider: str, response: requests.Response) -> str:
    """Build a safe error message (no credentials) from a failed HTTP call."""
    try:
        detail = response.json()
        detail = detail.get("error", detail)
        if isinstance(detail, dict):
            detail = detail.get("message") or json.dumps(detail)
        detail = str(detail)
    except Exception:  # noqa: BLE001 - error bodies are not always JSON
        detail = response.text or ""
    detail = " ".join(detail.split())[:300]
    if response.status_code in (401, 403):
        hint = "Check your API key / .env configuration."
    elif response.status_code == 429:
        hint = "Rate limit or quota exceeded - retry later or switch provider."
    else:
        hint = "Provider API call failed."
    return f"{provider} API error (HTTP {response.status_code}): {hint} {detail}".strip()


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def generate_text(prompt: str, *, system: str | None = None,
                  temperature: float = 0.2,
                  max_tokens: int | None = None) -> str:
    """Send a prompt to the configured provider and return plain text."""
    provider = get_provider()  # validates provider name

    last_error: LLMProviderError | None = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            if provider == "gemini":
                return _call_gemini(prompt, system, temperature, max_tokens)
            return _call_openrouter(prompt, system, temperature, max_tokens)
        except LLMProviderError as exc:
            last_error = exc
            # Never retry configuration errors (bad provider / missing key).
            if exc.status_code is None:
                raise
            retryable = exc.status_code == 429 or exc.status_code >= 500
            if not retryable or attempt == MAX_ATTEMPTS:
                raise
            logger.warning("LLM call failed (attempt %s/%s): %s",
                           attempt, MAX_ATTEMPTS, exc)
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)
        except requests.RequestException as exc:
            last_error = LLMProviderError(
                f"{provider} request failed: {type(exc).__name__}",
                provider=provider,
            )
            if attempt == MAX_ATTEMPTS:
                raise last_error from exc
            logger.warning("LLM network error (attempt %s/%s): %s",
                           attempt, MAX_ATTEMPTS, type(exc).__name__)
            time.sleep(RETRY_BACKOFF_SECONDS * attempt)

    raise last_error or LLMProviderError("LLM call failed.", provider=provider)


def _strip_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        first_newline = cleaned.find("\n")
        cleaned = cleaned[first_newline + 1:] if first_newline != -1 else cleaned
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3]
        cleaned = cleaned.strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end != -1 and end > start:
        cleaned = cleaned[start:end + 1]
    return cleaned.strip()


def generate_json(prompt: str, *, system: str | None = None,
                  temperature: float = 0.2,
                  max_tokens: int | None = None) -> Any:
    """Ask the model for JSON and parse it, retrying once on malformed output."""
    raw = generate_text(prompt, system=system, temperature=temperature,
                        max_tokens=max_tokens)
    try:
        return json.loads(_strip_fences(raw))
    except (json.JSONDecodeError, ValueError):
        logger.warning("Malformed JSON from model - retrying once")

    raw = generate_text(prompt, system=system, temperature=temperature,
                        max_tokens=max_tokens)
    try:
        return json.loads(_strip_fences(raw))
    except (json.JSONDecodeError, ValueError) as exc:
        provider = get_provider()
        raise LLMProviderError(
            "The model returned malformed JSON and the retry also failed. "
            "Try again or switch LLM_PROVIDER.",
            provider=provider,
        ) from exc


def generate_json_object(prompt: str, **kwargs: Any) -> dict[str, Any]:
    """Like ``generate_json`` but requires a JSON object (dict) response."""
    data = generate_json(prompt, **kwargs)
    if not isinstance(data, dict):
        raise LLMProviderError(
            "The model returned JSON that is not an object; "
            f"expected an object but got {type(data).__name__}.",
            provider=get_provider(),
        )
    return data
