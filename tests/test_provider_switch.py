"""Provider switch tests: the same agent code must work for gemini and
openrouter, with only .env configuration changing (Phase 20)."""

import json

import conftest

from utils import llm_provider


class _Response:
    def __init__(self, payload, status_code=200):
        self.status_code = status_code
        self._payload = payload
        self.text = json.dumps(payload)

    def json(self):
        return self._payload


def _install_transport(monkeypatch, provider):
    """Restore the real provider code and fake only the HTTP transport."""
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["headers"] = kwargs["headers"]
        if provider == "gemini":
            prompt = kwargs["json"]["contents"][0]["parts"][0]["text"]
        else:
            prompt = kwargs["json"]["messages"][-1]["content"]
            captured["model"] = kwargs["json"]["model"]

        text = conftest.fake_generate_text(prompt)
        if provider == "gemini":
            return _Response({"candidates": [{"content": {
                "parts": [{"text": text}]}}]})
        return _Response({"choices": [{"message": {"content": text}}]})

    monkeypatch.setattr(llm_provider, "generate_text",
                        conftest.REAL_GENERATE_TEXT)
    monkeypatch.setattr(llm_provider.requests, "post", fake_post)
    return captured


def test_pipeline_runs_on_gemini(client, sample_document, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "gemini-test-key")
    captured = _install_transport(monkeypatch, "gemini")

    response = client.post("/api/transform", json={"documents": [sample_document]})
    payload = json.loads(response.data.decode("utf-8"))

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["provider"]["provider"] == "gemini"
    assert "generativelanguage.googleapis.com" in captured["url"]
    assert captured["headers"]["x-goog-api-key"] == "gemini-test-key"
    assert payload["data"]["report"]["sections"]


def test_pipeline_runs_on_openrouter_without_agent_changes(
        client, sample_document, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openrouter")
    monkeypatch.setenv("OPENROUTER_API_KEY", "openrouter-test-key")
    monkeypatch.setenv("OPENROUTER_MODEL", "openrouter/free")
    captured = _install_transport(monkeypatch, "openrouter")

    response = client.post("/api/transform", json={"documents": [sample_document]})
    payload = json.loads(response.data.decode("utf-8"))

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["provider"]["provider"] == "openrouter"
    assert payload["provider"]["model"] == "openrouter/free"
    assert captured["url"] == "https://openrouter.ai/api/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer openrouter-test-key"
    assert captured["model"] == "openrouter/free"
    assert payload["data"]["report"]["sections"]
