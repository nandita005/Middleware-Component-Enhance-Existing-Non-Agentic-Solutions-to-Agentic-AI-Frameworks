import json

import pytest

from utils import llm_provider
from utils.llm_provider import LLMProviderError


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=None):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text if text is not None else json.dumps(self._payload)

    def json(self):
        return self._payload


def test_default_provider_is_gemini(monkeypatch):
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert llm_provider.get_provider() == "gemini"
    assert llm_provider.get_model() == "gemini-2.5-flash"


def test_provider_can_be_switched_to_openrouter(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    assert llm_provider.get_provider() == "openrouter"
    assert llm_provider.get_model() == "openrouter/free"


def test_invalid_provider_is_rejected(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "ollama")
    with pytest.raises(LLMProviderError) as exc:
        llm_provider.get_provider()
    message = str(exc.value)
    assert "ollama" in message
    assert "gemini" in message and "openrouter" in message


def test_missing_gemini_key_raises_clear_error(real_llm, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(LLMProviderError) as exc:
        real_llm.generate_text("hello")
    assert "GEMINI_API_KEY" in str(exc.value)


def test_missing_openrouter_key_raises_clear_error(real_llm, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(LLMProviderError) as exc:
        real_llm.generate_text("hello")
    assert "OPENROUTER_API_KEY" in str(exc.value)


def test_gemini_transport_request(real_llm, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "secret-key-value")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["headers"] = kwargs["headers"]
        captured["body"] = kwargs["json"]
        return FakeResponse(payload={
            "candidates": [{"content": {"parts": [{"text": "hi"}]}}]
        })

    monkeypatch.setattr(llm_provider.requests, "post", fake_post)

    result = real_llm.generate_text("say hi")

    assert result == "hi"
    assert "gemini-2.5-flash" in captured["url"]
    assert captured["headers"]["x-goog-api-key"] == "secret-key-value"
    assert captured["body"]["contents"][0]["parts"][0]["text"] == "say hi"


def test_openrouter_transport_request(real_llm, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-secret-value")
    monkeypatch.setenv("OPENROUTER_MODEL", "openrouter/free")
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["headers"] = kwargs["headers"]
        captured["body"] = kwargs["json"]
        return FakeResponse(payload={
            "choices": [{"message": {"role": "assistant", "content": "hey"}}]
        })

    monkeypatch.setattr(llm_provider.requests, "post", fake_post)

    result = real_llm.generate_text("say hey", system="be brief")

    assert result == "hey"
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer or-secret-value"
    assert captured["body"]["model"] == "openrouter/free"
    assert captured["body"]["messages"][0] == {"role": "system",
                                               "content": "be brief"}


def test_provider_http_error_is_structured(real_llm, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "or-secret-value")
    monkeypatch.setattr(
        llm_provider.requests, "post",
        lambda *a, **k: FakeResponse(status_code=401,
                                     payload={"error": {"message": "invalid key"}}),
    )

    with pytest.raises(LLMProviderError) as exc:
        real_llm.generate_text("hello")

    assert exc.value.status_code == 401
    assert "or-secret-value" not in str(exc.value)
    assert "401" in str(exc.value)


def test_malformed_model_output_raises(real_llm, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(llm_provider, "generate_text",
                        lambda *a, **k: "this is not json")

    with pytest.raises(LLMProviderError) as exc:
        real_llm.generate_json_object("{}")

    assert "malformed JSON" in str(exc.value)


def test_provider_status_never_exposes_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "super-secret-key-123")
    status = llm_provider.provider_status()

    assert status["provider"] == "gemini"
    assert status["api_key_configured"] is True
    assert "super-secret-key-123" not in json.dumps(status)
