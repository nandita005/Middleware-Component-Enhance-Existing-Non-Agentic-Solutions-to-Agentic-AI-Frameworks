# app.py
"""Agentic Transformation Middleware - canonical FastAPI application entry point.

Run with:
    uvicorn app:app --reload --port 5000

Pipeline:
    non-agentic system -> document/workflow input -> parsing -> knowledge
    analysis -> pattern recognition -> agent mapping -> scenario/impact
    estimation -> digital twin simulation -> transformation roadmap -> report
"""

from __future__ import annotations

import io
import json
import logging
import os
import uuid
from typing import Any

import PyPDF2
from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

from agents.knowledge_agent import analyze_content
from agents.llm_report_agent import generate_final_report, generate_llm_report
from agents.mapping_agent import map_to_framework
from agents.parsing_agent import parse_documents
from agents.pattern_agent import recognize_patterns
from agents.roadmap_agent import generate_roadmap
from agents.simulation_agent import simulate_agents
from digital_twin import (
    ScenarioSpec,
    SimulationError,
    build_twin,
    run_comparison,
)
from utils import rag as rag_service
from utils import vector_store
from utils.db_postgres import database_status, save_project, save_section, save_twin
from utils.llm_provider import LLMProviderError, provider_status
from utils.rag import context_block, retrieve_context

load_dotenv()

SERVICE = "agentic-transformation-middleware"
VERSION = "2.0.0"
ALLOWED_UPLOAD_EXTENSIONS = {".pdf", ".txt"}
MAX_BYTES = 200 * 1024 * 1024

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app")

app = FastAPI(
    title="Agentic Transformation Middleware",
    version=VERSION,
    description=(
        "Document input -> agentic workflow transformation pipeline with "
        "Weaviate-backed RAG, a local PostgreSQL persistence layer and a "
        "digital twin simulation engine."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ALLOW_ORIGINS", "*").split(","),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------------------------------------------------------------------
# Errors (structured and credential-free)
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


def _error(message: str, stage: str, status: int = 400) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"success": False, "error": message, "stage": stage},
    )


def _ok(payload: dict[str, Any], status: int = 200) -> JSONResponse:
    return JSONResponse(status_code=status, content={"success": True, **payload})


async def _run_stage(stage: str, fn, *args, **kwargs):
    """Run a pipeline stage in a worker thread so the event loop stays free."""
    try:
        return await run_in_threadpool(fn, *args, **kwargs)
    except LLMProviderError as exc:
        logger.error("[%s] LLM provider error: %s", stage, exc)
        status = exc.status_code or 500
        if not 400 <= status <= 599:
            status = 500
        raise StageError(str(exc), stage=stage, status=status) from exc
    except Exception as exc:
        logger.exception("[%s] stage failed", stage)
        raise StageError(
            f"{stage} stage failed: {exc}", stage=stage, status=500
        ) from exc


@app.exception_handler(InputError)
async def _input_error_handler(_request: Request, exc: InputError):
    return _error(str(exc), exc.stage, exc.status)


@app.exception_handler(StageError)
async def _stage_error_handler(_request: Request, exc: StageError):
    return _error(str(exc), exc.stage, exc.status)


@app.exception_handler(SimulationError)
async def _simulation_error_handler(_request: Request, exc: SimulationError):
    return _error(str(exc), "digital_twin", 400)


@app.exception_handler(LLMProviderError)
async def _provider_error_handler(_request: Request, exc: LLMProviderError):
    status = exc.status_code or 500
    if not 400 <= status <= 599:
        status = 500
    return _error(str(exc), "provider", status)


@app.exception_handler(RequestValidationError)
async def _validation_error_handler(_request: Request, exc: RequestValidationError):
    detail = exc.errors()[0] if exc.errors() else {}
    where = ".".join(str(part) for part in detail.get("loc", ())) or "body"
    message = detail.get("msg") or "Invalid request body."
    return _error(f"Malformed request ({where}): {message}.", "validation", 400)


@app.exception_handler(StarletteHTTPException)
async def _http_error_handler(request: Request, exc: StarletteHTTPException):
    if request.url.path.startswith("/api/"):
        if exc.status_code == 404:
            return _error("Endpoint not found.", "routing", 404)
        if exc.status_code == 405:
            return _error("Method not allowed for this endpoint.", "routing", 405)
        if exc.status_code == 413:
            return _error("Upload too large (max 200 MB).", "validation", 413)
        return _error(str(exc.detail), "routing", exc.status_code)
    return JSONResponse(
        status_code=exc.status_code, content={"detail": exc.detail}
    )


@app.exception_handler(Exception)
async def _unhandled_error_handler(_request: Request, exc: Exception):
    logger.exception("Unhandled error")
    return _error(f"Unexpected server error: {exc}", "server", 500)


@app.middleware("http")
async def _enforce_max_body(request: Request, call_next):
    length = request.headers.get("content-length")
    if length and length.isdigit() and int(length) > MAX_BYTES:
        return _error("Upload too large (max 200 MB).", "validation", 413)
    return await call_next(request)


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


async def _documents_from_uploads(uploads: list) -> list:
    documents = []
    if not uploads:
        raise InputError(
            "No file uploaded. Send multipart form data with a 'files' field.",
            400, "validation",
        )

    for upload in uploads:
        filename = (getattr(upload, "filename", "") or "").strip()
        if not filename:
            raise InputError(
                "Uploaded file is missing a file name.", 400, "validation"
            )

        extension = os.path.splitext(filename)[1].lower()
        if extension not in ALLOWED_UPLOAD_EXTENSIONS:
            raise InputError(
                f"Unsupported format '{extension or 'unknown'}' for "
                f"'{filename}'. Supported formats: pdf, txt.",
                415, "validation",
            )

        raw = await upload.read()
        if not raw:
            raise InputError(f"File '{filename}' is empty.", 400, "validation")

        if extension == ".pdf":
            text = await run_in_threadpool(extract_text_from_pdf_bytes, raw)
            if not text:
                raise InputError(
                    f"Could not extract text from '{filename}'. The PDF may be "
                    "invalid, corrupted or contain only images.",
                    422, "parsing",
                )
        else:
            text = raw.decode("utf-8", errors="replace").strip()
            if not text:
                raise InputError(
                    f"Document '{filename}' contains no text.", 422, "parsing"
                )

        documents.append({"name": filename, "content": text})

    return documents


def _documents_from_json(payload: Any) -> list:
    if not isinstance(payload, dict) or "documents" not in payload:
        raise InputError(
            "Malformed request: expected a JSON object with a 'documents' "
            "array, or a multipart file upload.",
            400, "validation",
        )

    documents = payload.get("documents")
    if not isinstance(documents, list) or not documents:
        raise InputError(
            "'documents' must be a non-empty array.", 400, "validation"
        )

    validated = []
    for index, doc in enumerate(documents):
        if not isinstance(doc, dict):
            raise InputError(
                f"documents[{index}] must be an object with 'name' and "
                "'content'.",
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


async def _multipart(request: Request) -> tuple[list, dict]:
    content_type = (request.headers.get("content-type") or "").lower()
    if not content_type.startswith("multipart/"):
        return [], {}
    form = await request.form()
    uploads = [
        value
        for key in ("files", "file")
        for value in form.getlist(key)
        if hasattr(value, "read")
    ]
    payload = form.get("payload")
    extra: dict[str, Any] = {}
    if isinstance(payload, str) and payload.strip():
        try:
            parsed = json.loads(payload)
            if isinstance(parsed, dict):
                extra = parsed
        except json.JSONDecodeError:
            logger.warning("Ignoring malformed multipart 'payload' field.")
    return uploads, extra


async def _json_payload(request: Request, *, strict: bool) -> dict:
    try:
        payload = await request.json()
    except Exception:  # noqa: BLE001 - malformed or missing body
        if strict:
            raise InputError(
                "Malformed request: JSON body expected.", 400, "validation"
            ) from None
        return {}
    if payload is None:
        if strict:
            raise InputError(
                "Malformed request: JSON body expected.", 400, "validation"
            )
        return {}
    if not isinstance(payload, dict):
        raise InputError(
            "Malformed request: expected a JSON object with a 'documents' "
            "array, or a multipart file upload.",
            400, "validation",
        )
    return payload


async def _body(request: Request, *, strict: bool = False) -> tuple[dict, list]:
    """Return ``(payload, documents)`` for either JSON or multipart bodies."""
    content_type = (request.headers.get("content-type") or "").lower()
    if content_type.startswith("multipart/"):
        uploads, extra = await _multipart(request)
        return extra, await _documents_from_uploads(uploads)

    payload = await _json_payload(request, strict=strict)
    return payload, _documents_from_json(payload)


async def _payload(request: Request) -> dict:
    """JSON body for stage endpoints (missing body degrades to an empty dict)."""
    return await _json_payload(request, strict=False)


# ---------------------------------------------------------------------------
# RAG helpers
# ---------------------------------------------------------------------------

def _query_from_documents(documents: list) -> str:
    return " ".join(
        str(doc.get("content") or "") for doc in documents or []
    )[:800]


async def _rag(stage: str, query: str, project_id: str | None = None) -> str:
    """Retrieve context for one stage and return a prompt-ready block."""
    try:
        result = await run_in_threadpool(
            retrieve_context, query, project_id=project_id, purpose=stage
        )
    except Exception as exc:  # noqa: BLE001 - retrieval must never break a stage
        logger.warning("RAG retrieval failed for %s: %s", stage, exc)
        return ""
    if result.get("degraded"):
        logger.info("RAG degraded for %s: %s", stage, result.get("message"))
    return context_block(result)


# ---------------------------------------------------------------------------
# Optional persistence (local PostgreSQL) - never breaks the main pipeline
# ---------------------------------------------------------------------------

async def _persist_report(payload: dict, results: dict) -> str | None:
    try:
        from utils.db_postgres import database_configured

        if not database_configured():
            return None

        company = (payload or {}).get("company_name") or "Unknown Company"
        project = (payload or {}).get("project_name") or "Agentic Middleware Analysis"
        project_id = save_project(company, project)
        if not project_id:
            return None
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
# Digital twin registry (DB when configured, in-process fallback otherwise)
# ---------------------------------------------------------------------------

_TWIN_STORE: dict[str, dict[str, Any]] = {}


async def _store_twin(
    project_id: str,
    domain: str,
    baseline,
    agentic,
    comparison: dict,
) -> None:
    record = {
        "project_id": project_id,
        "domain": domain,
        "baseline": baseline.model_dump(),
        "agentic": agentic.model_dump(),
        "simulation": comparison,
        "label": "simulated",
    }
    _TWIN_STORE[project_id] = record
    try:
        await run_in_threadpool(
            save_twin, project_id, domain, record, comparison, "simulated"
        )
    except Exception:  # noqa: BLE001 - persistence is best effort
        logger.warning("Digital twin not persisted to PostgreSQL")


async def _load_twin(project_id: str) -> dict[str, Any] | None:
    if project_id in _TWIN_STORE:
        return _TWIN_STORE[project_id]
    try:
        from utils.db_postgres import get_twin

        record = await run_in_threadpool(get_twin, project_id)
    except Exception:  # noqa: BLE001
        record = None
    if not record:
        return None
    graph = record.get("graph") or {}
    merged = {
        "project_id": project_id,
        "domain": record.get("domain") or "",
        "baseline": graph.get("baseline") or {},
        "agentic": graph.get("agentic") or {},
        "simulation": record.get("simulation") or {},
        "label": record.get("label") or "simulated",
    }
    _TWIN_STORE[project_id] = merged
    return merged


def _specs_from_payload(payload: dict) -> dict[str, ScenarioSpec] | None:
    raw = payload.get("scenarios")
    if not raw:
        return None
    if isinstance(raw, dict):
        return {
            name: ScenarioSpec(**{**value, "name": value.get("name", name),
                                  "kind": name})
            for name, value in raw.items()
            if isinstance(value, dict)
        }
    if isinstance(raw, list):
        specs = {}
        for value in raw:
            if not isinstance(value, dict):
                raise InputError(
                    "Each scenario must be an object.", 400, "validation"
                )
            spec = ScenarioSpec(**value)
            specs[spec.kind] = spec
        return specs or None
    raise InputError(
        "'scenarios' must be an object or an array of scenario objects.",
        400, "validation",
    )


def _build_twin_payload(
    payload: dict,
    *,
    default_project_id: str | None = None,
) -> tuple[Any, Any, dict, str]:
    analysis = payload.get("analysis")
    if not isinstance(analysis, dict) or not analysis:
        raise InputError("'analysis' object is required.", 400, "validation")

    framework = payload.get("framework") or {}
    parse = payload.get("parse") or {}
    project_id = str(
        payload.get("project_id") or default_project_id or uuid.uuid4()
    )
    company_name = str(payload.get("company_name") or "")

    volume = payload.get("volume_per_day", 100)
    try:
        volume = int(volume)
    except (TypeError, ValueError):
        raise InputError(
            "'volume_per_day' must be an integer.", 400, "validation"
        ) from None
    if volume <= 0:
        raise InputError(
            "'volume_per_day' must be a positive integer.", 400, "validation"
        )

    baseline, agentic = build_twin(
        analysis,
        framework,
        project_id=project_id,
        company_name=company_name,
        parse=parse,
        documents=payload.get("documents") or [],
        volume_per_day=volume,
    )
    comparison = run_comparison(baseline, agentic, _specs_from_payload(payload))
    return baseline, agentic, comparison, project_id


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

@app.get("/api/health")
async def health():
    status = provider_status()
    vector_status = await run_in_threadpool(vector_store.get_status)
    db_status = await run_in_threadpool(database_status)
    payload = {
        "status": "healthy",
        "service": SERVICE,
        "version": VERSION,
        "llm_provider": status.get("provider") if status.get("valid") else None,
        "model": status.get("model"),
        "llm_configured": status.get("api_key_configured", False),
        "vector_store": vector_status,
        "rag": "ready" if vector_status.get("connected") else "degraded",
        "database": db_status,
        "framework": "fastapi",
    }
    if not status.get("valid"):
        payload["llm_error"] = status.get("error")
    return payload


# ---------------------------------------------------------------------------
# Document ingestion
# ---------------------------------------------------------------------------

@app.post("/api/documents/upload")
async def upload_documents(request: Request):
    uploads, _ = await _multipart(request)
    documents = await _documents_from_uploads(uploads)

    project_id = str(uuid.uuid4())
    ingest = await run_in_threadpool(
        rag_service.ingest_documents, documents, project_id
    )

    return _ok({
        "document_count": len(documents),
        "documents": documents,
        "project_id": project_id,
        "rag": ingest,
    })


# ---------------------------------------------------------------------------
# Stage endpoints (preserved)
# ---------------------------------------------------------------------------

@app.post("/api/analyze/parse")
async def parse(request: Request):
    _, documents = await _body(request)
    return _ok({"data": await _run_stage("parsing", parse_documents, documents)})


@app.post("/api/analyze/content")
async def content(request: Request):
    payload, documents = await _body(request)
    block = await _rag(
        "knowledge_analysis",
        _query_from_documents(documents),
        payload.get("project_id"),
    )
    return _ok({
        "data": await _run_stage(
            "knowledge_analysis", analyze_content, documents,
            retrieved_context=block,
        )
    })


@app.post("/api/analyze/patterns")
async def patterns(request: Request):
    payload = await _payload(request)
    analysis = payload.get("analysis")
    if not isinstance(analysis, dict) or not analysis:
        raise InputError("'analysis' object is required.", 400, "validation")
    query = "workflow patterns bottlenecks inefficiencies " + json.dumps(
        [p.get("name") for p in analysis.get("processes") or []
         if isinstance(p, dict)][:20]
    )
    block = await _rag("pattern_recognition", query, payload.get("project_id"))
    return _ok({
        "data": await _run_stage(
            "pattern_recognition", recognize_patterns, analysis,
            retrieved_context=block,
        )
    })


@app.post("/api/analyze/framework")
async def framework(request: Request):
    payload = await _payload(request)
    analysis = payload.get("analysis")
    if not isinstance(analysis, dict) or not analysis:
        raise InputError("'analysis' object is required.", 400, "validation")
    patterns_data = payload.get("patterns") or {}
    query = "proposed ai agent system automation opportunities " + json.dumps(
        [p.get("type") for p in patterns_data.get("patterns") or []
         if isinstance(p, dict)][:20]
    )
    block = await _rag("agent_mapping", query, payload.get("project_id"))
    return _ok({
        "data": await _run_stage(
            "agent_mapping", map_to_framework, patterns_data, analysis,
            retrieved_context=block,
        )
    })


@app.post("/api/analyze/simulate")
async def simulate(request: Request):
    payload = await _payload(request)
    framework_data = payload.get("framework")
    if not isinstance(framework_data, dict) or not framework_data:
        raise InputError("'framework' object is required.", 400, "validation")
    document_count = payload.get("documentCount", 0)
    query = "scenario estimate impact projection agents " + json.dumps(
        [a.get("name") for a in framework_data.get("agents") or []
         if isinstance(a, dict)][:20]
    )
    block = await _rag("scenario_estimation", query, payload.get("project_id"))
    return _ok({
        "data": await _run_stage(
            "scenario_estimation", simulate_agents, framework_data,
            document_count, retrieved_context=block,
        )
    })


@app.post("/api/analyze/roadmap")
async def roadmap(request: Request):
    payload = await _payload(request)
    framework_data = payload.get("framework")
    if not isinstance(framework_data, dict) or not framework_data:
        raise InputError("'framework' object is required.", 400, "validation")
    simulation_data = payload.get("simulation") or {}
    query = "implementation roadmap phases risks roi timeline"
    block = await _rag("roadmap", query, payload.get("project_id"))
    return _ok({
        "data": await _run_stage(
            "roadmap", generate_roadmap, framework_data, simulation_data,
            retrieved_context=block,
        )
    })


# ---------------------------------------------------------------------------
# Digital twin endpoints
# ---------------------------------------------------------------------------

@app.post("/api/digital-twin/create")
async def digital_twin_create(request: Request):
    payload = await _payload(request)
    baseline, agentic, comparison, project_id = _build_twin_payload(payload)
    await _store_twin(project_id, baseline.domain, baseline, agentic, comparison)
    return _ok({
        "project_id": project_id,
        "twin": {
            "baseline": baseline.model_dump(),
            "agentic": agentic.model_dump(),
        },
        "simulation": comparison,
        "label": "simulated",
        "note": comparison.get("projection_label"),
    })


@app.post("/api/digital-twin/simulate")
async def digital_twin_simulate(request: Request):
    payload = await _payload(request)

    project_id = payload.get("project_id")
    stored = await _load_twin(str(project_id)) if project_id else None

    if stored:
        baseline_data = stored.get("baseline") or {}
        agentic_data = stored.get("agentic") or {}
    elif isinstance(payload.get("twin"), dict):
        baseline_data = (payload["twin"] or {}).get("baseline") or {}
        agentic_data = (payload["twin"] or {}).get("agentic") or {}
    else:
        baseline_data = payload.get("baseline") or {}
        agentic_data = payload.get("agentic") or {}

    if not baseline_data or not agentic_data:
        if payload.get("analysis"):
            baseline_data, agentic_data, _, project_id = _build_twin_payload(payload)
            baseline_data = baseline_data.model_dump()
            agentic_data = agentic_data.model_dump()
        else:
            raise InputError(
                "Provide 'project_id', a 'twin' object with baseline and "
                "agentic graphs, or an 'analysis' object to build one.",
                400, "validation",
            )

    from digital_twin.models import WorkflowGraph

    try:
        baseline = WorkflowGraph(**baseline_data)
        agentic = WorkflowGraph(**agentic_data)
    except Exception as exc:  # noqa: BLE001 - malformed twin payload
        raise InputError(
            f"Malformed digital twin graph: {exc}", 400, "validation"
        ) from None

    comparison = run_comparison(baseline, agentic, _specs_from_payload(payload))
    if project_id:
        await _store_twin(str(project_id), baseline.domain, baseline, agentic, comparison)

    return _ok({
        "project_id": str(project_id or "") or None,
        "simulation": comparison,
        "label": "simulated",
        "note": comparison.get("projection_label"),
    })


@app.get("/api/digital-twin/{project_id}")
async def digital_twin_get(project_id: str):
    stored = await _load_twin(project_id)
    if not stored:
        raise InputError(
            f"No digital twin found for project '{project_id}'.", 404, "validation"
        )
    return _ok({"project_id": project_id, **stored})


# ---------------------------------------------------------------------------
# Report endpoints
# ---------------------------------------------------------------------------

_REPORT_BODY_KEYS = ("documents", "analysis", "patterns", "framework",
                     "simulation", "roadmap", "report", "digital_twin")


@app.post("/api/report")
async def report(request: Request):
    """Generate one HTML report section from real pipeline payload."""
    payload = await _json_payload(request, strict=True)

    section = payload.get("section") or payload.get("type") or "report_section"
    body = payload.get("payload")
    if body is None:
        body = {key: payload[key] for key in _REPORT_BODY_KEYS if key in payload}
    if not body:
        raise InputError(
            "'payload' (or pipeline data such as 'documents'/'analysis') "
            "is required to generate a report section.",
            400, "validation",
        )

    documents = body.get("documents") or []
    query = "transformation report executive summary " + str(
        payload.get("section") or ""
    )
    block = await _rag(
        "report", query or _query_from_documents(documents),
        payload.get("project_id"),
    )
    html = await _run_stage(
        "report", generate_llm_report, str(section), body,
        retrieved_context=block,
    )
    return _ok({"section": section, "report": html})


@app.post("/api/transform")
async def transform(request: Request):
    """Full pipeline: parse -> analyze -> patterns -> map -> estimate ->
    digital twin -> roadmap -> final report."""
    payload, documents = await _body(request, strict=True)

    project_id = str(payload.get("project_id") or uuid.uuid4())
    ingest = await run_in_threadpool(
        rag_service.ingest_documents, documents, project_id, stage="transform"
    )
    logger.info("RAG ingestion: %s", ingest.get("status"))

    documents_query = _query_from_documents(documents)
    results: dict[str, Any] = {
        "parse": await _run_stage("parsing", parse_documents, documents),
    }
    results["analysis"] = await _run_stage(
        "knowledge_analysis", analyze_content, documents,
        retrieved_context=await _rag("knowledge_analysis", documents_query, project_id),
    )
    results["patterns"] = await _run_stage(
        "pattern_recognition", recognize_patterns, results["analysis"],
        retrieved_context=await _rag(
            "pattern_recognition",
            "workflow patterns bottlenecks " + documents_query[:300],
            project_id,
        ),
    )
    results["framework"] = await _run_stage(
        "agent_mapping", map_to_framework, results["patterns"], results["analysis"],
        retrieved_context=await _rag(
            "agent_mapping", "proposed ai agent system automation " + documents_query[:300],
            project_id,
        ),
    )
    results["simulation"] = await _run_stage(
        "scenario_estimation", simulate_agents, results["framework"],
        len(documents),
        retrieved_context=await _rag(
            "scenario_estimation", "scenario estimate impact projection",
            project_id,
        ),
    )

    baseline, agentic, comparison, _ = _build_twin_payload(
        {
            "analysis": results["analysis"],
            "framework": results["framework"],
            "parse": results["parse"],
            "documents": documents,
            "company_name": payload.get("company_name") or "",
            "project_id": project_id,
            "volume_per_day": payload.get("volume_per_day", 100),
        }
    )
    await _store_twin(project_id, baseline.domain, baseline, agentic, comparison)
    results["digital_twin"] = {
        "project_id": project_id,
        "label": "simulated",
        "comparison": comparison,
        "baseline_graph": baseline.model_dump(),
        "agentic_graph": agentic.model_dump(),
        "note": comparison.get("projection_label"),
    }

    results["roadmap"] = await _run_stage(
        "roadmap", generate_roadmap, results["framework"], results["simulation"],
        retrieved_context=await _rag(
            "roadmap", "implementation roadmap phases risks roi", project_id
        ),
    )
    results["report"] = await _run_stage(
        "report", generate_final_report, results,
        retrieved_context=await _rag(
            "report",
            "executive summary transformation report " + documents_query[:300],
            project_id,
        ),
    )

    persisted = await _persist_report(payload, results)

    return _ok({
        "data": results,
        "provider": provider_status(),
        "project_id": persisted or project_id,
        "rag": ingest,
        "database": await run_in_threadpool(database_status),
    })


# ---------------------------------------------------------------------------
# Fallback routes + optional static frontend bundle
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Optional static frontend bundle (served only after `npm run build`)
# ---------------------------------------------------------------------------

try:
    from admin_api import admin_router

    app.include_router(admin_router)
except Exception:  # noqa: BLE001 - database support is optional
    logger.warning("Admin API disabled (database support unavailable)")


@app.get("/api/{path:path}")
@app.post("/api/{path:path}")
async def unknown_api(path: str):
    raise InputError("Endpoint not found.", 404, "routing")


_DIST = os.path.join(BASE_DIR, "frontend", "dist")
if os.path.isdir(_DIST):
    from starlette.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=_DIST, html=True), name="frontend")
else:
    @app.get("/")
    async def root():
        return {
            "service": SERVICE,
            "version": VERSION,
            "message": (
                "Backend is running. Start the UI with `npm run dev` inside "
                "frontend/, or build it with `npm run build` to serve it from "
                "this server."
            ),
            "docs": "/docs",
        }


if __name__ == "__main__":
    import uvicorn

    status = provider_status()
    print("\n" + "=" * 60)
    print("AGENTIC TRANSFORMATION MIDDLEWARE (FastAPI)")
    print("=" * 60)
    print(f"Provider : {status.get('provider')}")
    print(f"Model    : {status.get('model') or 'n/a'}")
    print(f"API key  : {'configured' if status.get('api_key_configured') else 'MISSING'}")
    print(f"Vector   : {vector_store.get_status().get('mode')}")
    print(f"Database : {database_status().get('mode')}")
    print("Endpoints: GET  /api/health")
    print("           POST /api/documents/upload")
    print("           POST /api/transform")
    print("           POST /api/report")
    print("           POST /api/digital-twin/{create,simulate}")
    print("           GET  /api/digital-twin/{project_id}")
    print("           POST /api/analyze/{parse,content,patterns,framework,"
          "simulate,roadmap}")
    print("           GET  /docs")
    print("=" * 60 + "\n")

    reload = (os.getenv("RELOAD", "0") == "1"
              or os.getenv("FLASK_DEBUG", "0") == "1")
    uvicorn.run(
        "app:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "5000")),
        reload=reload,
    )
