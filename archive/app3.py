# app3.py
import os
import io
import json
import time
import logging

from flask import Flask, request, jsonify, send_from_directory, abort
from flask_cors import CORS
import PyPDF2
from dotenv import load_dotenv

# Register blueprint for admin / digital twin API (assumed present)
from admin_api import admin_bp

# Agents (assumed present)
from agents.parsing_agent import parse_documents
from agents.knowledge_agent import analyze_content
from agents.pattern_agent import recognize_patterns
from agents.mapping_agent import map_to_framework
from agents.simulation_agent import simulate_agents
from agents.roadmap_agent import generate_roadmap

# Gemini (Google) LLM
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted  # handle quota errors

# DB + Vector helpers (assumed present)
from utils.db_postgres import save_project, save_section
from utils.db_weaviate import index_chunk
from utils.embeddings import get_embedding

# ================================
# INITIAL SETUP
# ================================
load_dotenv()

GEMINI_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_KEY:
    logging.warning("GEMINI_API_KEY not found in environment. LLM calls will fail unless provided.")
else:
    genai.configure(api_key=GEMINI_KEY)

# Paths
BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))          # .../backend
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)                       # .../agentic-middleware
FRONTEND_DIR = os.path.join(PROJECT_ROOT, "frontend")

UPLOAD_FOLDER = os.path.join(BACKEND_DIR, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

MAX_BYTES = 200 * 1024 * 1024

# Flask app — serve static from frontend folder so routes like /frontend/twin/twin.html work
app = Flask(
    __name__,
    static_folder=FRONTEND_DIR,
    template_folder=BACKEND_DIR,
)
CORS(app)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_BYTES

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app3")

# register admin / digital-twin API blueprint
app.register_blueprint(admin_bp)


# ================================
# HELPERS
# ================================
def extract_text_from_pdf_bytes(b: bytes) -> str:
    try:
        reader = PyPDF2.PdfReader(io.BytesIO(b))
        return "\n\n".join([p.extract_text() or "" for p in reader.pages])
    except Exception:
        logger.exception("PDF extraction error")
        return ""


def chunk_text(text: str, size: int = 15000):
    """Split long text into safe chunks (preserve newlines where possible)."""
    out = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + size, n)
        nl = text.rfind("\n", start, end)
        if nl > start:
            end = nl
        out.append(text[start:end])
        start = end
    return out


def clean_text(text):
    """Removes non-printable characters while preserving common whitespace."""
    if text is None:
        return ""
    return "".join(c for c in str(text) if c.isprintable() or c in "\n\t ")


def safe_to_str(obj):
    """Convert anything to safe string for prompt/meta storage."""
    try:
        if isinstance(obj, str):
            return clean_text(obj)
        return clean_text(json.dumps(obj, ensure_ascii=False))
    except Exception:
        return clean_text(str(obj))


def _extract_text_from_model_response(res):
    """
    Extract text from Gemini SDK response in a resilient way.
    Returns string (may be empty).
    """
    if not res:
        return ""
    # Try common shapes
    if isinstance(res, dict):
        # some SDKs return { 'output': '...' } or nested
        if "text" in res:
            return str(res.get("text") or "")
        if "output" in res:
            out = res.get("output")
            if isinstance(out, str):
                return out
            # sometimes output is list/dict
            try:
                return json.dumps(out, ensure_ascii=False)
            except Exception:
                return str(out)
    # object with attribute .text
    text = getattr(res, "text", None)
    if isinstance(text, str):
        return text
    # fallback to string representation
    try:
        return str(res)
    except Exception:
        return ""


# ================================
# HEALTH CHECK
# ================================
@app.route("/api/health", methods=["GET"])
def health():
    return jsonify(
        {
            "status": "ok",
            "gemini_api_key_loaded": bool(GEMINI_KEY),
        }
    )


# ================================
# REAL LLM SECTION REPORT ENDPOINT
# ================================
@app.route("/api/report", methods=["POST"])
def generate_report():
    """
    Generates HTML for a requested section from uploaded documents, stores
    the HTML in Postgres (Neon) and indexes the text in Weaviate.
    Graceful behavior:
      - If Gemini quota is exhausted, attempts local analyze_content() fallback.
      - If fallback fails, returns 429 with Retry-After header.
    """
    try:
        data = request.json or {}
        section = data.get("section", "")
        documents = data.get("documents", [])

        company_name = data.get("company_name", "Unknown Company")
        project_name = data.get("project_name", "Agentic Middleware Analysis")
        project_id = data.get("project_id")  # optional

        if not documents:
            return jsonify({"success": False, "error": "No documents provided"}), 400

        # Combine and clean documents
        combined = ""
        meta = []
        for d in documents:
            name = d.get("name", "unknown")
            content = clean_text(d.get("content", "") or "")
            meta.append({"name": name, "length": len(content)})
            combined += f"\n\n--- Document: {name} ---\n{content}"

        # If too large, attempt summarization via analysis agent, else chunk
        if len(combined) > 15000:
            try:
                logger.info("[LLM] Large document — summarizing with analyze_content agent")
                summary = analyze_content(documents)
                summary_text = safe_to_str(summary)
                combined = summary_text[:15000]
            except Exception:
                logger.exception("[LLM] Summarization via agent failed; falling back to chunking")
                pieces = chunk_text(combined, 5000)
                combined = "\n\n".join(pieces[:3])

        human_section = section.replace("_", " ").title()

        prompt = f"""
You are an AI assistant that ONLY summarizes facts present in the provided DOCUMENT TEXT.

SECTION REQUESTED: {human_section}

DOCUMENT METADATA:
{json.dumps(meta, indent=2)}

DOCUMENT TEXT:
------------------------------
{combined}
------------------------------

RULES:
- Extract ONLY factual information present verbatim or paraphrased from the document.
- If a requested fact is not present, respond exactly: "Information not available in the provided document."
- Output ONLY valid HTML elements (<h2>, <h3>, <p>, <ul>, <li>, <div>). Do not output markdown or code blocks.
- Keep HTML minimal and directly embeddable in a webpage.

Produce the HTML now:
"""

        # LLM call with retries and graceful fallback on quota exhaustion
        if not GEMINI_KEY:
            logger.error("GEMINI_API_KEY not configured — cannot call LLM")
            return jsonify({"success": False, "error": "LLM API key not configured"}), 500

        model = genai.GenerativeModel("gemini-2.5-flash")
        html = ""
        last_err = None

        for attempt in range(3):
            try:
                logger.info(f"[LLM] Sending generate_content attempt {attempt + 1} for section={section}")
                res = model.generate_content(prompt)
                html = _extract_text_from_model_response(res).strip()
                if not html:
                    raise ValueError("Empty LLM response")
                # success
                break

            except ResourceExhausted as re:
                # Quota hit — try local fallback, otherwise return 429 to client
                last_err = re
                logger.warning("[LLM] ResourceExhausted from Gemini: %s", re)
                # Try local fallback
                try:
                    logger.info("[LLM] Attempting local analyze_content() fallback due to quota")
                    fallback = analyze_content(documents)
                    fallback_text = safe_to_str(fallback).strip()
                    if fallback_text:
                        html = f"<div><h3>Fallback summary (local agent)</h3><div>{fallback_text}</div></div>"
                        logger.info("[LLM] Using fallback analyze_content output")
                        break
                except Exception:
                    logger.exception("[LLM] Local fallback analyze_content() also failed")

                retry_after = 30
                logger.error("[LLM] No fallback available, returning 429 Retry-After=%s", retry_after)
                return (
                    jsonify({
                        "success": False,
                        "error": "LLM quota exceeded. Please retry after some time.",
                        "retry_after": retry_after
                    }),
                    429,
                    {"Retry-After": str(retry_after)}
                )

            except Exception as e:
                last_err = e
                logger.exception("[LLM] Attempt %s failed", attempt + 1)
                # exponential-ish backoff
                time.sleep(min(5, 1 + attempt * 1.5))

        if not html:
            logger.error("[LLM] All attempts failed; last error: %s", last_err)
            return jsonify({"success": False, "error": str(last_err) or "LLM failure"}), 500

        # Store results (best-effort; failures shouldn't break response)
        if not project_id:
            try:
                project_id = save_project(company_name=company_name, project_name=project_name)
                logger.info(f"[Neon] Created project {project_id} ({company_name} / {project_name})")
            except Exception:
                logger.exception("[Neon] Failed to create project")
                project_id = None

        if project_id:
            try:
                save_section(
                    project_id=project_id,
                    section_name=section or "unspecified_section",
                    content=html,
                    extra_json={"meta": meta},
                )
                logger.info(f"[Neon] Saved section '{section}' for project {project_id}'")
            except Exception:
                logger.exception(f"[Neon] Failed to save section '{section}'")

        # Embedding & index
        try:
            embedding = get_embedding(html)
            index_chunk(
                project_id=project_id or "no_project",
                section_name=section or "unspecified_section",
                content=html,
                embedding=embedding,
            )
            logger.info("[Weaviate] Indexed section chunk")
        except Exception:
            logger.exception("[Weaviate] Failed to index section (non-fatal)")

        return jsonify(
            {
                "success": True,
                "report": html,
                "project_id": project_id,
                "company_name": company_name,
                "project_name": project_name,
            }
        )

    except Exception:
        logger.exception("[/api/report] Unhandled error")
        return jsonify({"success": False, "error": "Internal server error"}), 500


# ================================
# AGENT PIPELINE ENDPOINTS
# (these mirror your previous design)
# ================================
@app.route("/api/analyze/parse", methods=["POST"])
def parse_route():
    try:
        documents = request.json.get("documents", [])
        return jsonify({"success": True, "data": parse_documents(documents)})
    except Exception:
        logger.exception("parse_route failed")
        return jsonify({"success": False, "error": "parse failure"}), 500


@app.route("/api/analyze/content", methods=["POST"])
def content_route():
    try:
        documents = request.json.get("documents", [])
        return jsonify({"success": True, "data": analyze_content(documents)})
    except Exception:
        logger.exception("content_route failed")
        return jsonify({"success": False, "error": "content analysis failure"}), 500


@app.route("/api/analyze/patterns", methods=["POST"])
def patterns_route():
    try:
        analysis = request.json.get("analysis", {})
        return jsonify({"success": True, "data": recognize_patterns(analysis)})
    except Exception:
        logger.exception("patterns_route failed")
        return jsonify({"success": False, "error": "pattern recognition failure"}), 500


@app.route("/api/analyze/framework", methods=["POST"])
def framework_route():
    try:
        data = request.json
        return jsonify(
            {
                "success": True,
                "data": map_to_framework(data.get("patterns", {}), data.get("analysis", {})),
            }
        )
    except Exception:
        logger.exception("framework_route failed")
        return jsonify({"success": False, "error": "framework mapping failure"}), 500


@app.route("/api/analyze/simulate", methods=["POST"])
def simulate_route():
    try:
        data = request.json
        return jsonify(
            {
                "success": True,
                "data": simulate_agents(data.get("framework", {}), data.get("documentCount", 0)),
            }
        )
    except Exception:
        logger.exception("simulate_route failed")
        return jsonify({"success": False, "error": "simulation failure"}), 500


@app.route("/api/analyze/roadmap", methods=["POST"])
def roadmap_route():
    try:
        data = request.json
        return jsonify(
            {
                "success": True,
                "data": generate_roadmap(data.get("framework", {}), data.get("simulation", {})),
            }
        )
    except Exception:
        logger.exception("roadmap_route failed")
        return jsonify({"success": False, "error": "roadmap generation failure"}), 500


# ================================
# FRONTEND SERVING
# ================================
@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def serve_frontend(path):
    """
    Serve static frontend files located in the /frontend directory.

    - "/" or "/index3.html" -> frontend/index3.html
    - otherwise: serve the file relative to FRONTEND_DIR or the project root if the path points outside frontend
    """
    # default -> serve main app UI (index3.html if present, otherwise index.html)
    if path == "" or path == "index3.html":
        index_file = "index3.html" if os.path.exists(os.path.join(FRONTEND_DIR, "index3.html")) else "index.html"
        try:
            return send_from_directory(FRONTEND_DIR, index_file)
        except Exception:
            logger.exception("Failed to serve index file")
            abort(404)

    # if the requested file exists under frontend, serve it
    candidate = os.path.normpath(os.path.join(FRONTEND_DIR, path))
    if candidate.startswith(os.path.normpath(FRONTEND_DIR)) and os.path.exists(candidate):
        directory, filename = os.path.split(candidate)
        return send_from_directory(directory, filename)

    # fallback: check project root (allows paths like /frontend/twin/twin.html if frontend folder moved)
    candidate_root = os.path.normpath(os.path.join(PROJECT_ROOT, path))
    if os.path.exists(candidate_root):
        directory, filename = os.path.split(candidate_root)
        return send_from_directory(directory, filename)

    return "Not Found", 404


# ================================
# RUN SERVER
# ================================
if __name__ == "__main__":
    print("\n" + "=" * 60)
    print("🚀 Agentic Backend Running (app3.py)")
    print(f"Gemini Key Loaded: {bool(GEMINI_KEY)}")
    print("URL: http://localhost:5000")
    print("=" * 60 + "\n")

    # debug=True for development; remove or set to False for production
    app.run(host="0.0.0.0", port=5000, debug=True)
