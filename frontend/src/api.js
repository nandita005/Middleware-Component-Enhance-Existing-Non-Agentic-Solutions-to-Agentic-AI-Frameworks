// API client for the Agentic Transformation Middleware backend.
// Endpoints and payload shapes mirror app.py exactly.

const API_BASE = import.meta.env.VITE_API_BASE || "";

export const QUOTA_MESSAGE =
  "LLM provider quota exceeded. Please try again when the provider quota resets or switch provider.";

export const STAGES = [
  { key: "parsing", label: "Parsing", endpoint: "/api/analyze/parse" },
  { key: "knowledge_analysis", label: "Content Analysis", endpoint: "/api/analyze/content" },
  { key: "pattern_recognition", label: "Pattern Recognition", endpoint: "/api/analyze/patterns" },
  { key: "agent_mapping", label: "Agent Mapping", endpoint: "/api/analyze/framework" },
  { key: "scenario_estimation", label: "Simulation / Impact", endpoint: "/api/analyze/simulate" },
  { key: "roadmap", label: "Roadmap", endpoint: "/api/analyze/roadmap" },
  { key: "report", label: "Final Report", endpoint: "/api/report" },
];

export class ApiError extends Error {
  constructor(message, { status = 0, stage = null, quota = false } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.stage = stage;
    this.quota = quota;
  }
}

function isQuotaError(status, message) {
  const m = (message || "").toLowerCase();
  return status === 429 || m.includes("429") || m.includes("quota") || m.includes("rate limit");
}

async function parseError(response) {
  let body = null;
  try {
    body = await response.json();
  } catch {
    /* non-JSON error body */
  }
  const message = body?.error || `Request failed (HTTP ${response.status})`;
  return new ApiError(message, {
    status: response.status,
    stage: body?.stage ?? null,
    quota: isQuotaError(response.status, message),
  });
}

async function get(path) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`);
  } catch {
    throw new ApiError("Cannot reach the backend at http://127.0.0.1:5000", {
      status: 0,
      stage: "network",
    });
  }
  if (!response.ok) throw await parseError(response);
  return response.json();
}

async function post(path, body) {
  let response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Cannot reach the backend at http://127.0.0.1:5000", {
      status: 0,
      stage: "network",
    });
  }
  if (!response.ok) throw await parseError(response);
  return response.json();
}

/** GET /api/health -> { status, service, llm_provider, model, llm_configured, version, llm_error? } */
export function fetchHealth() {
  return get("/api/health");
}

/** POST /api/documents/upload (multipart, field name: "files") */
export async function uploadDocuments(file) {
  const form = new FormData();
  form.append("files", file, file.name);
  let response;
  try {
    response = await fetch(`${API_BASE}/api/documents/upload`, {
      method: "POST",
      body: form,
    });
  } catch {
    throw new ApiError("Cannot reach the backend at http://127.0.0.1:5000", {
      status: 0,
      stage: "network",
    });
  }
  if (!response.ok) throw await parseError(response);
  return response.json();
}

/**
 * Run the full pipeline stage by stage so the UI can show genuine
 * Pending -> Processing -> Completed/Failed status per stage.
 *
 * Each call is a real backend endpoint from app.py; nothing is simulated.
 * Returns { data, provider } in the same shape as /api/transform's `data`.
 */
export async function runPipeline(file, { onStageUpdate } = {}) {
  const update = (index, patch) => onStageUpdate?.(index, patch);
  const data = {};

  async function stage(index, fn) {
    update(index, { status: "processing" });
    try {
      const result = await fn();
      update(index, { status: "completed" });
      return result;
    } catch (error) {
      update(index, { status: "failed" });
      throw error;
    }
  }

  // Upload once (no LLM cost) so every later stage can be sent as JSON,
  // then parse. Both run under stage index 0 (Parsing).
  let documents = null;
  let documentCount = 0;
  await stage(0, async () => {
    const uploaded = await uploadDocuments(file);
    documents = uploaded.documents;
    documentCount = uploaded.document_count;
    const res = await post("/api/analyze/parse", { documents });
    data.parse = res.data;
  });

  await stage(1, async () => {
    const res = await post("/api/analyze/content", { documents });
    data.analysis = res.data;
  });

  await stage(2, async () => {
    const res = await post("/api/analyze/patterns", { analysis: data.analysis });
    data.patterns = res.data;
  });

  await stage(3, async () => {
    const res = await post("/api/analyze/framework", {
      analysis: data.analysis,
      patterns: data.patterns,
    });
    data.framework = res.data;
  });

  await stage(4, async () => {
    const res = await post("/api/analyze/simulate", {
      framework: data.framework,
      documentCount,
    });
    data.simulation = res.data;

    // Deterministic digital twin: baseline vs agentic graphs, simulated metrics.
    const twin = await post("/api/digital-twin/create", {
      analysis: data.analysis,
      framework: data.framework,
      parse: data.parse,
      documents,
    });
    data.digital_twin = {
      project_id: twin.project_id,
      label: twin.label,
      note: twin.note,
      comparison: twin.simulation,
      baseline_graph: twin.twin?.baseline,
      agentic_graph: twin.twin?.agentic,
    };
  });

  await stage(5, async () => {
    const res = await post("/api/analyze/roadmap", {
      framework: data.framework,
      simulation: data.simulation,
    });
    data.roadmap = res.data;
  });

  // Real HTML generated by the backend from the pipeline outputs above.
  await stage(6, async () => {
    const res = await post("/api/report", {
      section: "transformation_report",
      payload: {
        documents,
        parse: data.parse,
        analysis: data.analysis,
        patterns: data.patterns,
        framework: data.framework,
        simulation: data.simulation,
        digital_twin: data.digital_twin,
        roadmap: data.roadmap,
      },
    });
    data.report = { section: res.section, html: res.report };
  });

  return { data };
}

/** POST /api/digital-twin/create - build baseline + agentic graphs. */
export function createDigitalTwin(payload) {
  return post("/api/digital-twin/create", payload);
}

/** POST /api/digital-twin/simulate - re-run the twin simulation. */
export function simulateDigitalTwin(payload) {
  return post("/api/digital-twin/simulate", payload);
}

/** GET /api/digital-twin/{project_id} - read a stored twin. */
export function fetchDigitalTwin(projectId) {
  return get(`/api/digital-twin/${projectId}`);
}
