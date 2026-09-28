import json

from helpers import make_pdf


def _json(response):
    return response.json()


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

def test_health_endpoint(client, monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    response = client.get("/api/health")
    payload = _json(response)

    assert response.status_code == 200
    assert payload["status"] == "healthy"
    assert payload["service"] == "agentic-transformation-middleware"
    assert payload["llm_provider"] == "gemini"
    assert payload["framework"] == "fastapi"
    assert payload["version"]
    assert payload["vector_store"]["configured"] is False
    assert payload["database"]["configured"] is False
    assert "test-key-not-real" not in response.text


# ---------------------------------------------------------------------------
# Input handling
# ---------------------------------------------------------------------------

def test_upload_text_file(client):
    files = {"files": ("workflow.txt", b"Manual order workflow", "text/plain")}
    response = client.post("/api/documents/upload", files=files)
    payload = _json(response)

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["document_count"] == 1
    assert payload["documents"][0]["content"].startswith("Manual order")
    assert payload["rag"]["degraded"] is True


def test_upload_pdf(client):
    files = {"files": ("sop.pdf", make_pdf("Order intake SOP"), "application/pdf")}
    response = client.post("/api/documents/upload", files=files)
    payload = _json(response)

    assert response.status_code == 200
    assert "Order intake SOP" in payload["documents"][0]["content"]


def test_upload_missing_file(client):
    response = client.post("/api/documents/upload", data={})
    payload = _json(response)

    assert response.status_code == 400
    assert payload["success"] is False
    assert payload["stage"] == "validation"


def test_upload_unsupported_format(client):
    files = {"files": ("image.png", b"\x89PNG", "image/png")}
    response = client.post("/api/documents/upload", files=files)
    payload = _json(response)

    assert response.status_code == 415
    assert "Unsupported format" in payload["error"]


def test_upload_invalid_pdf(client):
    files = {"files": ("broken.pdf", b"this is not a pdf", "application/pdf")}
    response = client.post("/api/documents/upload", files=files)
    payload = _json(response)

    assert response.status_code == 422
    assert payload["stage"] == "parsing"


def test_upload_empty_file(client):
    files = {"files": ("empty.txt", b"", "text/plain")}
    response = client.post("/api/documents/upload", files=files)
    payload = _json(response)

    assert response.status_code == 400
    assert "empty" in payload["error"].lower()


def test_transform_rejects_empty_documents(client):
    response = client.post("/api/transform", json={"documents": []})
    payload = _json(response)

    assert response.status_code == 400
    assert payload["success"] is False
    assert payload["stage"] == "validation"


def test_transform_rejects_empty_document_content(client):
    response = client.post(
        "/api/transform",
        json={"documents": [{"name": "a.txt", "content": "   "}]},
    )
    payload = _json(response)

    assert response.status_code == 400
    assert "empty" in payload["error"].lower()


def test_transform_rejects_malformed_body(client):
    response = client.post(
        "/api/transform",
        content="{not json",
        headers={"content-type": "application/json"},
    )
    payload = _json(response)

    assert response.status_code == 400
    assert payload["success"] is False
    assert payload["stage"] == "validation"


def test_unknown_api_endpoint_returns_json_404(client):
    response = client.get("/api/does-not-exist")
    payload = _json(response)

    assert response.status_code == 404
    assert payload["success"] is False


# ---------------------------------------------------------------------------
# Stage endpoints (preserved)
# ---------------------------------------------------------------------------

def test_parse_stage_endpoint(client, sample_document):
    response = client.post("/api/analyze/parse",
                           json={"documents": [sample_document]})
    payload = _json(response)

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["primary_domain"] == "Order to Cash"


def test_pattern_stage_endpoint_requires_analysis(client):
    response = client.post("/api/analyze/patterns", json={})
    payload = _json(response)

    assert response.status_code == 400
    assert payload["stage"] == "validation"


# ---------------------------------------------------------------------------
# Full transformation pipeline
# ---------------------------------------------------------------------------

def test_transform_pipeline_end_to_end(client, sample_document):
    response = client.post("/api/transform",
                           json={"documents": [sample_document],
                                 "company_name": "Acme"})
    payload = _json(response)

    assert response.status_code == 200
    data = payload["data"]
    assert payload["success"] is True
    assert payload["provider"]["provider"] == "gemini"
    assert payload["project_id"]
    assert payload["rag"]["status"] == "unavailable"

    for key in ("parse", "analysis", "patterns", "framework", "simulation",
                "roadmap", "report", "digital_twin"):
        assert key in data, f"missing pipeline stage: {key}"

    assert data["parse"]["primary_domain"] == "Order to Cash"
    assert data["analysis"]["processes"], "knowledge analysis returned nothing"
    assert data["patterns"]["patterns"], "no patterns detected"
    assert data["framework"]["agents"], "no candidate agents proposed"
    assert "projected_impact" in data["simulation"]
    assert data["roadmap"]["phases"], "no roadmap phases"
    assert len(data["report"]["sections"]) == 13
    assert data["report"]["executive_summary"]["text"]

    twin = data["digital_twin"]
    assert twin["label"] == "simulated"
    assert twin["comparison"]["baseline"]["label"] == "simulated"
    assert twin["comparison"]["agentic"]["label"] == "simulated"
    assert twin["comparison"]["deltas"]
    assert data["report"]["sections"][9]["content"]["digital_twin_simulation"]

    # projections must be labelled, never presented as measurements
    report_text = json.dumps(payload)
    assert "projected_impact" in report_text
    assert "success_rate" not in report_text
    assert "fit_score" not in report_text

    # every report section declares its provenance
    for section in data["report"]["sections"]:
        assert section["source"] in (
            "actual_input_analysis", "llm_generated_proposal",
            "llm_generated_projection")


def test_transform_accepts_pdf_upload(client):
    files = {"files": ("sop.pdf", make_pdf("Order intake SOP"), "application/pdf")}
    response = client.post("/api/transform", files=files)
    payload = _json(response)

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["data"]["report"]["html"]


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

def test_provider_failure_returns_structured_error(client, sample_document,
                                                   monkeypatch):
    from utils.llm_provider import LLMProviderError

    def broken_generate_text(*args, **kwargs):
        raise LLMProviderError("GEMINI_API_KEY missing", provider="gemini")

    monkeypatch.setattr("utils.llm_provider.generate_text", broken_generate_text)

    response = client.post("/api/transform",
                           json={"documents": [sample_document]})
    payload = _json(response)

    assert response.status_code == 500
    assert payload["success"] is False
    assert payload["stage"] == "parsing"
    assert "GEMINI_API_KEY" in payload["error"]
    assert "test-key-not-real" not in response.text


def test_report_endpoint_generates_html(client, sample_document):
    response = client.post("/api/report",
                           json={"section": "current_workflow",
                                 "documents": [sample_document]})
    payload = _json(response)

    assert response.status_code == 200
    assert payload["success"] is True
    assert "<h2>" in payload["report"]


def test_report_endpoint_requires_payload(client):
    response = client.post("/api/report", json={"section": "x"})
    payload = _json(response)

    assert response.status_code == 400
    assert payload["stage"] == "validation"
