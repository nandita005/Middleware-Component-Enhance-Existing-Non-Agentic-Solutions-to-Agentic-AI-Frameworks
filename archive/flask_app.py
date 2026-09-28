# app.py
"""Agentic Transformation Middleware - canonical application entry point.

Run with:  python app.py

Pipeline:
    non-agentic system -> document/workflow input -> parsing -> knowledge
    analysis -> pattern recognition -> agent mapping -> scenario/impact
    estimation -> transformation roadmap -> final report
"""

import io
import logging
import os

import PyPDF2
from dotenv import load_dotenv
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS

from agents.knowledge_agent import analyze_content
from agents.llm_report_agent import generate_final_report, generate_llm_report
from agents.mapping_agent import map_to_framework
from agents.parsing_agent import parse_documents
from agents.pattern_agent import recognize_patterns
from agents.roadmap_agent import generate_roadmap
from agents.simulation_agent import simulate_agents
from utils.llm_provider import LLMProviderError, provider_status

load_dotenv()

SERVICE = "agentic-transformation-middleware"
VERSION = "1.0.0"
ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".txt"}
MAX_BYTES = 200 * 1024 * 1024

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(__name__, static_folder=BASE_DIR, template_folder=BASE_DIR)
CORS(app)
app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")

# Optional PostgreSQL-backed admin views (report persistence is best effort).
try:
    from admin_api import admin_bp
    app.register_blueprint(admin_bp)
except Exception:  # noqa: BLE001 - psycopg2 optional at runtime
    logger.warning("Admin API disabled (database support unavailable)")


# ---------------------------------------------------------------------------
# Errors
# ---------------------------------------------------------------------------

class InputError(Exception):
    """Invalid client input."""

    def __init__(self, message: str, status: int = 400, stage: str = "validation"):
        super().__init__(message)
        self.status = status
        self.stage = stage


class StageError(Exception):
    """A pipeline stage failed."""

    def __init__(self, message: str, stage: str, status: int = 500):
        super().__init__(message)
        self.stage = stage
        self.status = status


def _error(message: str, stage: str, status: int = 400):
    return jsonify({"success": False, "error": message, "stage": stage}), status


def _run_stage(stage: str, fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except LLMProviderError as exc:
        logger.error("[%s] LLM provider error: %s", stage, exc)
        raise StageError(str(exc), stage=stage, status=500) from exc
    except Exception as exc:
        logger.exception("[%s] stage failed", stage)
        raise StageError(f"{stage} stage failed: {exc}", stage=stage,
                         status=500) from exc


@app.errorhandler(413)
def request_too_large(_error_obj):
    return _error("Upload too large (max 200 MB).", "validation", 413)


@app.errorhandler(404)
def not_found(error_obj):
    if request.path.startswith("/api/"):
        return _error("Endpoint not found.", "routing", 404)
    return error_obj


# ---------------------------------------------------------------------------
# Input handling
# ---------------------------------------------------------------------------

def extract_text_from_pdf_bytes(b: bytes) -> str:
    try:
        reader = PyPDF2.PdfReader(io.BytesIO(b))
        pages = []
        for page in reader.pages:
            try:
                pages.append(page.extract_text() or "")
            except Exception:  # noqa: BLE001 - skip unreadable pages
                pages.append("")
        return "\n\n".join(pages).strip()
    except Exception:
        logger.exception("PDF extraction error")
        return ""


def _documents_from_files(files) -> list:
    documents = []
    if not files:
        raise InputError(
            "No file uploaded. Send multipart form data with a 'files' field.",
            400, "validation",
        )

    for storage in files:
        filename = (storage.filename or "").strip()
        if not filename:
            raise InputError("Uploaded file is missing a file name.", 400,
                             "validation")

        extension = os.path.splitext(filename)[1].lower()
        if extension not in ALLOWED_UPLOAD_EXTENSIONS:
            raise InputError(
                f"Unsupported format '{extension or 'unknown'}' for '{filename}'. "
                "Supported formats: pdf, txt.",
                415, "validation",
            )

        raw = storage.read()
        if not raw:
            raise InputError(f"File '{filename}' is empty.", 400, "validation")

        if extension == ".pdf":
            text = extract_text_from_pdf_bytes(raw)
            if not text:
                raise InputError(
                    f"Could not extract text from '{filename}'. The PDF may be "
                    "invalid, corrupted or contain only images.",
                    422, "parsing",
                )
        else:
            text = raw.decode("utf-8", errors="replace").strip()
            if not text:
                raise InputError(f"Document '{filename}' contains no text.",
                                 422, "parsing")

        documents.append({"name": filename, "content": text})

    return documents


def _documents_from_json(payload) -> list:
    if not isinstance(payload, dict) or "documents" not in payload:
        raise InputError(
            "Malformed request: expected a JSON object with a 'documents' array, "
            "or a multipart file upload.",
            400, "validation",
        )

    documents = payload.get("documents")
    if not isinstance(documents, list) or not documents:
        raise InputError("'documents' must be a non-empty array.", 400,
                         "validation")

    validated = []
    for index, doc in enumerate(documents):
        if not isinstance(doc, dict):
            raise InputError(
                f"documents[{index}] must be an object with 'name' and 'content'.",
                400, "validation",
            )
        content = doc.get("content")
        if not isinstance(content, str) or not content.strip():
            raise InputError(
                f"documents[{index}] has missing or empty 'content'.",
                400, "validation",
            )
        validated.append({
            "name": str(doc.get("name") or f"document-{index + 1}"),
            "content": content,
        })
    return validated


def _get_documents() -> list:
    if request.files:
        return _documents_from_files(request.files.getlist("files") or
                                     request.files.getlist("file"))

    payload = request.get_json(silent=True)
    if payload is None:
        raise InputError(
            "Malformed request: expected JSON body with a 'documents' array, "
            "or a multipart file upload.",
            400, "validation",
        )
    return _documents_from_json(payload)


# ---------------------------------------------------------------------------
# Optional persistence (PostgreSQL) - never breaks the main pipeline
# ---------------------------------------------------------------------------

def _persist_report(payload, results):
    try:
        from utils.db_postgres import database_configured, save_project, save_section
        if not database_configured():
            return None

        company = (payload or {}).get("company_name") or "Unknown Company"
        project = (payload or {}).get("project_name") or "Agentic Middleware Analysis"
        project_id = save_project(company, project)
        save_section(
            project_id=project_id,
            section_name="final_report",
            content=(results.get("report") or {}).get("html") or "",
            extra_json={"provider": provider_status().get("provider")},
        )
        logger.info("Persisted report for project %s", project_id)
        return project_id
    except Exception:
        logger.exception("Report persistence skipped (database unavailable)")
        return None


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.route("/api/health", methods=["GET"])
def health():
    status = provider_status()
    payload = {
        "status": "healthy",
        "service": SERVICE,
        "llm_provider": status.get("provider") if status.get("valid") else None,
        "model": status.get("model"),
        "llm_configured": status.get("api_key_configured", False),
        "version": VERSION,
    }
    if not status.get("valid"):
        payload["llm_error"] = status.get("error")
    return jsonify(payload)


# ---------------------------------------------------------------------------
# Document ingestion
# ---------------------------------------------------------------------------

@app.route("/api/documents/upload", methods=["POST"])
def upload_documents():
    try:
        documents = _documents_from_files(
            request.files.getlist("files") or request.files.getlist("file")
        )
        return jsonify({
            "success": True,
            "document_count": len(documents),
            "documents": documents,
        })
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)


# ---------------------------------------------------------------------------
# Stage endpoints (preserved)
# ---------------------------------------------------------------------------

@app.route("/api/analyze/parse", methods=["POST"])
def parse():
    try:
        documents = _get_documents()
        return jsonify({"success": True,
                        "data": _run_stage("parsing", parse_documents, documents)})
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)
    except StageError as exc:
        return _error(str(exc), exc.stage, exc.status)


@app.route("/api/analyze/content", methods=["POST"])
def content():
    try:
        documents = _get_documents()
        return jsonify({"success": True,
                        "data": _run_stage("knowledge_analysis", analyze_content,
                                           documents)})
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)
    except StageError as exc:
        return _error(str(exc), exc.stage, exc.status)


@app.route("/api/analyze/patterns", methods=["POST"])
def patterns():
    try:
        payload = request.get_json(silent=True) or {}
        analysis = payload.get("analysis")
        if not isinstance(analysis, dict) or not analysis:
            raise InputError("'analysis' object is required.", 400, "validation")
        return jsonify({"success": True,
                        "data": _run_stage("pattern_recognition",
                                           recognize_patterns, analysis)})
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)
    except StageError as exc:
        return _error(str(exc), exc.stage, exc.status)


@app.route("/api/analyze/framework", methods=["POST"])
def framework():
    try:
        payload = request.get_json(silent=True) or {}
        analysis = payload.get("analysis")
        if not isinstance(analysis, dict) or not analysis:
            raise InputError("'analysis' object is required.", 400, "validation")
        patterns_data = payload.get("patterns") or {}
        return jsonify({"success": True,
                        "data": _run_stage("agent_mapping", map_to_framework,
                                           patterns_data, analysis)})
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)
    except StageError as exc:
        return _error(str(exc), exc.stage, exc.status)


@app.route("/api/analyze/simulate", methods=["POST"])
def simulate():
    try:
        payload = request.get_json(silent=True) or {}
        framework_data = payload.get("framework")
        if not isinstance(framework_data, dict) or not framework_data:
            raise InputError("'framework' object is required.", 400, "validation")
        document_count = payload.get("documentCount", 0)
        return jsonify({"success": True,
                        "data": _run_stage("scenario_estimation", simulate_agents,
                                           framework_data, document_count)})
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)
    except StageError as exc:
        return _error(str(exc), exc.stage, exc.status)


@app.route("/api/analyze/roadmap", methods=["POST"])
def roadmap():
    try:
        payload = request.get_json(silent=True) or {}
        framework_data = payload.get("framework")
        if not isinstance(framework_data, dict) or not framework_data:
            raise InputError("'framework' object is required.", 400, "validation")
        simulation_data = payload.get("simulation") or {}
        return jsonify({"success": True,
                        "data": _run_stage("roadmap", generate_roadmap,
                                           framework_data, simulation_data)})
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)
    except StageError as exc:
        return _error(str(exc), exc.stage, exc.status)


# ---------------------------------------------------------------------------
# Report endpoints
# ---------------------------------------------------------------------------

_REPORT_BODY_KEYS = ("documents", "analysis", "patterns", "framework",
                     "simulation", "roadmap", "report")


@app.route("/api/report", methods=["POST"])
def report():
    """Generate one HTML report section from real pipeline payload."""
    try:
        payload = request.get_json(silent=True)
        if payload is None:
            raise InputError("Malformed request: JSON body expected.", 400,
                             "validation")

        section = payload.get("section") or payload.get("type") or "report_section"
        body = payload.get("payload")
        if body is None:
            body = {key: payload[key] for key in _REPORT_BODY_KEYS
                    if key in payload}
        if not body:
            raise InputError(
                "'payload' (or pipeline data such as 'documents'/'analysis') "
                "is required to generate a report section.",
                400, "validation",
            )

        html = _run_stage("report", generate_llm_report, str(section), body)
        return jsonify({"success": True, "section": section, "report": html})
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)
    except StageError as exc:
        return _error(str(exc), exc.stage, exc.status)


@app.route("/api/transform", methods=["POST"])
def transform():
    """Full pipeline: parse -> analyze -> patterns -> map -> estimate ->
    roadmap -> final report."""
    try:
        payload = request.get_json(silent=True) or {}
        documents = _get_documents()

        results = {
            "parse": _run_stage("parsing", parse_documents, documents),
            "analysis": _run_stage("knowledge_analysis", analyze_content, documents),
        }
        results["patterns"] = _run_stage("pattern_recognition",
                                         recognize_patterns, results["analysis"])
        results["framework"] = _run_stage("agent_mapping", map_to_framework,
                                          results["patterns"], results["analysis"])
        results["simulation"] = _run_stage("scenario_estimation", simulate_agents,
                                           results["framework"], len(documents))
        results["roadmap"] = _run_stage("roadmap", generate_roadmap,
                                        results["framework"], results["simulation"])
        results["report"] = _run_stage("report", generate_final_report, results)

        project_id = _persist_report(payload, results)

        return jsonify({
            "success": True,
            "data": results,
            "provider": provider_status(),
            "project_id": project_id,
        })
    except InputError as exc:
        return _error(str(exc), exc.stage, exc.status)
    except StageError as exc:
        return _error(str(exc), exc.stage, exc.status)


# ---------------------------------------------------------------------------
# Static files
# ---------------------------------------------------------------------------

@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    if path.startswith("api/"):
        return _error("Endpoint not found.", "routing", 404)

    if path in ("", "index3.html", "index.html"):
        for candidate in ("index3.html", "index.html"):
            if os.path.exists(os.path.join(BASE_DIR, candidate)):
                return send_from_directory(BASE_DIR, candidate)
        message = ("Agentic Transformation Middleware is running. "
                   "No frontend bundle is bundled with this repository.")
        return (message, 200)

    full_path = os.path.normpath(os.path.join(BASE_DIR, path))
    if full_path.startswith(BASE_DIR) and os.path.exists(full_path) \
            and os.path.isfile(full_path):
        return send_from_directory(BASE_DIR, path)

    return ("Not Found", 404)


if __name__ == "__main__":
    status = provider_status()
    print("\n" + "=" * 60)
    print("AGENTIC TRANSFORMATION MIDDLEWARE")
    print("=" * 60)
    print(f"Provider : {status.get('provider')}")
    print(f"Model    : {status.get('model') or 'n/a'}")
    print(f"API key  : {'configured' if status.get('api_key_configured') else 'MISSING'}")
    print("Endpoints: GET  /api/health")
    print("           POST /api/documents/upload")
    print("           POST /api/transform")
    print("           POST /api/report")
    print("           POST /api/analyze/{parse,content,patterns,framework,"
          "simulate,roadmap}")
    print("=" * 60 + "\n")

    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port,
            debug=os.getenv("FLASK_DEBUG", "0") == "1")
