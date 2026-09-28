# Agentic Transformation Middleware

**FastAPI** backend + **React/Vite** frontend for turning existing **non-agentic**
business workflows into proposed **agentic AI** architectures.

Upload a workflow document (PDF/TXT) → seven-stage analysis pipeline →
Weaviate-backed RAG retrieval → digital twin simulation → proposed agents,
projected impact, a phased roadmap and a final HTML report.

> **Analysis/design tool.** It does not deploy agents and does not claim
> measured performance. Every forward-looking figure is a model-generated
> **projection** and every digital-twin figure is labelled **simulated** —
> never a measurement.

**Stack:** FastAPI · Uvicorn · Weaviate (RAG, optional) · PostgreSQL (local,
optional) · SQLAlchemy · React 18 + Vite 6.

---

## Quick Start (Interview / Demo)

Two terminals. Roughly 3–5 minutes.

### Terminal 1 — Backend

```bash
# 1. Clone the repository
git clone https://github.com/nandita005/Middleware-Component-Enhance-Existing-Non-Agentic-Solutions-to-Agentic-AI-Frameworks
cd Middleware-Component-Enhance-Existing-Non-Agentic-Solutions-to-Agentic-AI-Frameworks

# 2. Create the Python virtual environment
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux / macOS
source .venv/bin/activate

# 3. Install backend requirements
pip install -r requirements.txt

# 4. Configure environment
copy .env.example .env        # Windows
# cp .env.example .env        # Linux / macOS
# ...then edit .env and set your provider key (see "LLM Providers" below)

# 5. Run the backend (canonical command)
uvicorn app:app --reload --port 5000
# equivalent convenience entry point:  python app.py
```

Backend is up at **http://localhost:5000**:

| Check | URL |
|-------|-----|
| Health | <http://localhost:5000/api/health> |
| **Swagger UI** | <http://localhost:5000/docs> |
| OpenAPI JSON | <http://localhost:5000/openapi.json> |

### Terminal 2 — Frontend

```bash
# 6. Open a second terminal, then activate the same venv
cd Middleware-Component-Enhance-Existing-Non-Agentic-Solutions-to-Agentic-AI-Frameworks
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS

# 7-9. Frontend dependencies + dev server
cd frontend
npm install
npm run dev
```

Open **<http://localhost:5173>** — the dashboard should show
`healthy` with your configured provider. Upload a workflow PDF and click
**Analyze Workflow**.

> **No Conda required.** Plain `python -m venv` only.

---

## LLM Providers

One abstraction layer (`utils/llm_provider.py`). Agents never import a
provider SDK directly and never hard-code a key, so switching is a `.env`
change only.

| Provider | `LLM_PROVIDER` | API key variable | Default model |
|----------|----------------|------------------|---------------|
| Google Gemini | `gemini` | `GEMINI_API_KEY` | `gemini-2.5-flash` |
| OpenRouter | `openrouter` | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL` (`openrouter/free`) |

```ini
# .env
LLM_PROVIDER=openrouter
GEMINI_API_KEY=
OPENROUTER_API_KEY=
OPENROUTER_MODEL=openrouter/free
```

Free-tier usage is subject to the provider's rate limits and daily caps.
When a run hits a provider limit the API returns a structured `429` and the
frontend shows: *"LLM provider quota exceeded. Please try again when the
provider quota resets or switch provider."*

### ⚠️ Keep `.env` out of Git

`.env` contains real API keys. It is listed in `.gitignore` and **must never
be committed**. `.env.example` holds empty placeholders only. If a key is
ever committed, **revoke and rotate it** immediately.

---

## RAG Retrieval Layer (Weaviate)

Pipeline prompts are enriched with retrieved context from your documents
(`utils/rag.py` → `utils/vector_store.py` → `utils/embeddings.py`).

```ini
# .env — leave empty to run without retrieval
WEAVIATE_URL=
WEAVIATE_API_KEY=
```

| Setting | Behaviour |
|---------|-----------|
| `WEAVIATE_URL` empty | **degraded mode** — stages run without retrieved context and say so |
| Local instance, no auth | set the URL only (e.g. `http://localhost:8080`), leave the key empty |
| Weaviate Cloud | set both URL and API key |

- The client is the official **Weaviate v4 Python client**, configured from
  environment variables only — no credentials are hard-coded or logged.
- Every stage that uses retrieval (`knowledge`, `pattern`, `mapping`,
  `simulation`, `roadmap`, `report`) accepts a `retrieved_context` argument
  and reports `RAG degraded: …` when retrieval is unavailable. The pipeline
  never fails because a vector store is missing.
- Embeddings are deterministic local feature-hash vectors (256-dim), so no
  embedding API key is required.

---

## Local PostgreSQL (optional persistence)

Projects, report sections, documents, runs and digital twins are persisted
with SQLAlchemy 2.0 (`models/database.py`, `utils/db_postgres.py`).

```ini
# .env
DATABASE_URL=postgresql://postgres:password@localhost:5432/middleware_db
```

Create the database once:

```bash
psql -U postgres -c "CREATE DATABASE middleware_db;"
```

| Setting | Behaviour |
|---------|-----------|
| PostgreSQL reachable | `database.mode: "connected"` — projects and reports are saved |
| Not reachable / no `DATABASE_URL` | **degraded mode** — the API still works, `project_id` is returned but nothing is persisted |

The default target is your **local** PostgreSQL instance.

---

## Digital Twin

`digital_twin/` builds a workflow graph from your analysis and runs a
deterministic discrete-event simulation of the **baseline (non-agentic)**
process versus the **agentic** proposal.

- All twin metrics are labelled `simulated` / `projected` — they are model
  outputs for planning, not measured throughput.
- Twin results are embedded in the final report (section 10,
  `digital_twin_simulation`) and summarised in the executive summary.
- The frontend has a dedicated **Digital Twin** screen showing metric cards,
  a delta table with direction pills, baseline/agentic graph nodes,
  assumptions and a **Re-simulate** action.

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/api/digital-twin/create` | Build + simulate from an `analysis` payload |
| POST | `/api/digital-twin/simulate` | Re-run from `project_id`, `twin` graphs or `analysis` |
| GET | `/api/digital-twin/{project_id}` | Fetch a stored twin |

```bash
curl -X POST http://localhost:5000/api/digital-twin/create \
  -H "Content-Type: application/json" \
  -d @examples/customer-support-workflow.json
```

A runnable sample lives at `examples/customer-support-workflow.json`.

---

## API Endpoints

Interactive documentation: **<http://localhost:5000/docs>** (Swagger UI).

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/health` | Service, provider, RAG and database status (no secrets) |
| POST | `/api/documents/upload` | Upload PDF/TXT → `[{name, content}]` + RAG ingestion |
| POST | `/api/transform` | Full pipeline (7 stages + digital twin) → structured report |
| POST | `/api/report` | One HTML report section from a pipeline payload |
| POST | `/api/analyze/parse` | Stage 1 — Parsing |
| POST | `/api/analyze/content` | Stage 2 — Content analysis |
| POST | `/api/analyze/patterns` | Stage 3 — Pattern recognition (needs `analysis`) |
| POST | `/api/analyze/framework` | Stage 4 — Agent mapping (needs `analysis`) |
| POST | `/api/analyze/simulate` | Stage 5 — Impact estimate (needs `framework`) |
| POST | `/api/analyze/roadmap` | Stage 6 — Roadmap (needs `framework`) |
| POST | `/api/digital-twin/create` | Build + simulate the twin |
| POST | `/api/digital-twin/simulate` | Re-simulate a twin |
| GET | `/api/digital-twin/{project_id}` | Stored twin for a project |
| GET | `/api/admin/status` | Service status |
| GET | `/api/admin/projects` | Persisted projects (needs PostgreSQL) |
| GET | `/api/admin/projects/{id}` | One project + sections |
| GET | `/api/admin/overview` | DB stats |

### Error shape

```json
{ "success": false, "error": "description", "stage": "parsing" }
```

Stages: `validation`, `parsing`, `knowledge_analysis`, `pattern_recognition`,
`agent_mapping`, `scenario_estimation`, `roadmap`, `report`, `database`,
`routing`. Unknown `/api/...` paths return `404` in the same shape; wrong
methods return `405`; oversized bodies return `413`; unexpected failures
return a structured `500`.

### Example

```bash
# Health
curl http://localhost:5000/api/health

# Upload a document (also ingests into Weaviate when configured)
curl -F "files=@order_sop.pdf" http://localhost:5000/api/documents/upload

# Run the whole pipeline (multipart or JSON)
curl -F "files=@order_sop.pdf" http://localhost:5000/api/transform
curl -X POST http://localhost:5000/api/transform \
  -H "Content-Type: application/json" \
  -d '{"company_name":"Acme","documents":[{"name":"order_sop.pdf","content":"<text>"}]}'
```

Response (abridged):

```json
{
  "success": true,
  "provider": { "provider": "openrouter", "model": "openrouter/free", "api_key_configured": true },
  "data": {
    "parse":       { "primary_domain": "Order-to-Cash", "summary": "..." },
    "analysis":    { "processes": [], "inefficiencies": [], "bottlenecks": [] },
    "patterns":    { "patterns": [], "estimated_impact_metrics": {} },
    "framework":   { "agents": [], "tools_required": [], "human_oversight": [] },
    "simulation":  { "scenario": {}, "projected_impact": {}, "limitations": [] },
    "digital_twin": { "project_id": "...", "label": "simulated",
                      "comparison": {}, "baseline_graph": {}, "agentic_graph": {},
                      "note": "All values below are simulated/projection outputs..." },
    "roadmap":     { "phases": [], "risks": [], "projected_roi": {} },
    "report":      { "executive_summary": {}, "sections": [], "html": "<article>...</article>" }
  },
  "rag": { "status": "degraded", "mode": "..." },
  "database": { "mode": "degraded" },
  "project_id": null
}
```

---

## Frontend (React + Vite)

A professional operator console for the backend API — **unchanged in
structure**: React 18, Vite 6, JavaScript (JSX), plain modern CSS, dev-server
proxy for CORS-free API calls.

| Screen | What it shows |
|--------|---------------|
| **Dashboard** | Service health, provider/model, RAG + database badges, pipeline overview |
| **Upload Workflow** | Drag & drop PDF/TXT, selected filename, **Analyze Workflow**, loading + error states |
| **Pipeline** | 7 stages as `Pending → Processing → Completed / Failed`, with progress rail |
| **Analysis Results** | Processes, inefficiencies, bottlenecks, patterns, tools, workflow relationships, human-in-the-loop controls, implementation requirements, projected impact |
| **Proposed Agents** | Per agent: name, responsibility, tools, inputs, outputs, human oversight |
| **Digital Twin** | Metric cards, delta table with direction pills, baseline/agentic graphs, assumptions, **Re-simulate** |
| **Roadmap** | Phases as a visual timeline + ROI cards, risks, success criteria |
| **Final Report** | The backend-generated HTML report, rendered in-panel |

Pipeline status is real, not animated: the UI calls the individual stage
endpoints in sequence (`/api/analyze/parse` → `content` → `patterns` →
`framework` → `simulate` → `digital-twin/create` → `roadmap` → `/api/report`)
and halts at whichever stage fails.

```bash
cd frontend
npm run dev        # http://localhost:5173
npm run build      # production build → frontend/dist
npm run preview    # preview the production build on :4173
```

- Vite proxies `/api` → `http://127.0.0.1:5000` (`frontend/vite.config.js`).
- FastAPI also serves the built bundle from `frontend/dist` when present, so
  `uvicorn app:app --port 5000` alone also works for demos.
- CORS origins are controlled by `CORS_ALLOW_ORIGINS` in `.env`.

---

## Architecture

```
Non-Agentic System
      ↓
Document / Workflow Input        (PDF / TXT upload or JSON documents)
      ↓
RAG ingestion → Weaviate          utils/rag.py + utils/vector_store.py  (optional)
      ↓
Parsing                          agents/parsing_agent.py
      ↓
Knowledge / Content Analysis     agents/knowledge_agent.py   ─┐
      ↓                                                        │ retrieved
Pattern Recognition              agents/pattern_agent.py      │ context
      ↓                                                        │ injected
Agent Mapping                    agents/mapping_agent.py      │ into every
      ↓                                                        │ stage prompt
Scenario / Impact Estimation     agents/simulation_agent.py   ─┘
      ↓
Digital Twin simulation          digital_twin/ (models, engine, scenarios, metrics)
      ↓
Transformation Roadmap           agents/roadmap_agent.py
      ↓
Final Report (+ twin section)    agents/llm_report_agent.py
      ↓
PostgreSQL persistence           models/database.py + utils/db_postgres.py  (optional)
      ↓
React/Vite Console               frontend/  →  http://localhost:5173
```

```
Agent → utils/llm_provider.py → Gemini  or  OpenRouter
Agent → utils/rag.py → utils/vector_store.py → Weaviate   (optional)
App   → utils/db_postgres.py → local PostgreSQL           (optional)
```

Service degradation is explicit, never silent: `/api/health` reports
`vector_store`, `rag`, `database`, `llm_configured` and `framework`.

---

## Report Provenance

Every report section is tagged:

| Tag | Meaning |
|-----|---------|
| `actual_input_analysis` | Derived from the documents you supplied |
| `llm_generated_proposal` | LLM-generated design proposal based on that analysis |
| `llm_generated_projection` | LLM-generated projection/estimate — **not** a measurement |

Digital twin output is additionally labelled `simulated` / `projected`
(`label`, `note` and per-metric `basis` fields).

---

## Tech Stack

**Backend**
- Python 3, **FastAPI**, **Uvicorn**, Starlette
- **Weaviate v4 client** + local deterministic embeddings (RAG)
- **SQLAlchemy 2.0** + **psycopg2-binary** (local PostgreSQL)
- PyPDF2 (PDF text extraction), python-multipart, python-dotenv, requests, pydantic
- pytest, httpx (tests), ruff (lint)

**Frontend**
- React 18, Vite 6, JavaScript/JSX, plain modern CSS

No message queue, no Kubernetes, no authentication layer.

---

## Testing

```bash
# Backend suite (70 tests — LLM transport and Weaviate are mocked)
python -m pytest tests -q

# Lint
python -m ruff check .

# Frontend production build (catches syntax/import errors)
cd frontend && npm run build
```

Coverage includes: health/provider selection, invalid provider, missing API
key, document parsing (including a generated PDF), orchestration, report
generation, error shapes, both provider transports, the digital-twin engine
(graph validation, deterministic simulation, metric deltas), vector-store
configuration/degradation (no hardcoded credentials), the PostgreSQL layer
(unconfigured + SQLite round-trip), and quality gates (requirements match
the runtime stack, `app.py` is the FastAPI entry point, agents accept
`retrieved_context`, no Flask/Neon leftovers).

Tests run fully offline — no API key and no running server required.

---

## Project Structure

```
├── app.py                      # FastAPI entry point + all API routes
├── admin_api.py                # /api/admin/* router
├── requirements.txt
├── README.md
├── .env.example                # committed template (empty placeholders)
├── .gitignore                  # ignores .env, .venv/, __pycache__/, dist
├── ruff.toml
├── examples/
│   └── customer-support-workflow.json   # runnable /api/transform sample
│
├── agents/                     # 7 pipeline stages — provider independent
│   ├── parsing_agent.py
│   ├── knowledge_agent.py
│   ├── pattern_agent.py
│   ├── mapping_agent.py
│   ├── simulation_agent.py
│   ├── roadmap_agent.py
│   └── llm_report_agent.py
│
├── digital_twin/               # deterministic workflow simulation
│   ├── models.py               # graphs, specs, metrics, comparisons
│   ├── scenarios.py            # baseline vs agentic construction
│   ├── engine.py               # discrete-event simulation + validation
│   └── metrics.py              # deltas, summaries, direction rules
│
├── models/
│   └── database.py             # SQLAlchemy ORM (Project, Document, ReportSection, Run, Twin)
│
├── utils/
│   ├── llm_provider.py         # gemini / openrouter abstraction
│   ├── embeddings.py           # local feature-hash embeddings
│   ├── vector_store.py         # Weaviate client (env-only config, degrades safely)
│   ├── rag.py                  # chunking, ingestion, retrieval
│   └── db_postgres.py          # local PostgreSQL access (degrades safely)
│
├── tests/                      # pytest suite (mocked LLM + Weaviate)
├── archive/                    # archived legacy Flask code (not imported)
│
└── frontend/                   # React + Vite console
    ├── package.json
    ├── vite.config.js          # dev server + /api proxy → :5000
    └── src/
        ├── App.jsx             # layout, routing, pipeline state
        ├── api.js              # API client + stage sequencing (incl. twin)
        └── components/
            ├── Sidebar.jsx
            ├── Dashboard.jsx
            ├── Upload.jsx
            ├── Pipeline.jsx
            ├── AnalysisResults.jsx
            ├── AgentCards.jsx
            ├── DigitalTwin.jsx
            ├── RoadmapTimeline.jsx
            └── ReportPanel.jsx
```

---

## Limitations

- **All impact values are projected, model-generated estimates** for the
  described scenario — not empirical benchmarks, measured results or
  financial forecasts. ROI figures are labelled `projected_roi`.
- **All digital-twin figures are `simulated`/`projected`** — a planning
  model built from your analysis, not observed throughput.
- The proposed architecture, agents, tools and roadmap are design
  suggestions produced from the supplied documents — they have not been
  implemented.
- RAG requires a reachable Weaviate instance; otherwise stages run in
  documented degraded mode with no retrieved context.
- Persistence requires local PostgreSQL with `middleware_db` created;
  otherwise the service runs in degraded mode and does not save projects.
- Analysis quality depends on the clarity of the input document; scanned
  or image-only PDFs with no text layer cannot be parsed.
- Free-tier provider usage (Gemini free tier, OpenRouter free models) is
  subject to the provider's rate limits, daily caps and model availability.
- The bundled Uvicorn configuration is intended for local demos; use a
  production ASGI server and process manager for deployment.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `ruff` not recognized | `python -m ruff check .` (ruff is in `requirements.txt`) |
| Frontend shows "backend offline" | Start the backend: `uvicorn app:app --reload --port 5000` |
| `429` / "quota exceeded" | Provider free-tier limit reached — wait for reset or switch `LLM_PROVIDER` in `.env` |
| `Missing API key` | Set `GEMINI_API_KEY` or `OPENROUTER_API_KEY` in `.env` |
| `rag: degraded` | Expected when `WEAVIATE_URL` is empty, or Weaviate is not running — start it / set the URL |
| `database.mode: degraded` | PostgreSQL not reachable — start it and `CREATE DATABASE middleware_db;`, check `DATABASE_URL` |
| PDF upload → `422` | PDF has no extractable text layer (scanned/image PDF) |
| Port already in use | Change `--port` (backend) or stop the other Vite instance |
| Swagger UI empty | Restart the server after editing routes; check `/openapi.json` |

---

## Future Improvements

- Streaming responses for long documents
- Additional document formats (DOCX)
- Export the final report to Markdown/PDF
- Persist the Weaviate collection name per project
