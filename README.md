# Agentic Transformation Middleware

Flask backend + React/Vite frontend for turning existing **non-agentic**
business workflows into proposed **agentic AI** architectures.

Upload a workflow document (PDF/TXT) → seven-stage analysis pipeline →
proposed agents, projected impact, a phased roadmap and a final HTML report.

> **Analysis/design tool.** It does not deploy agents and does not claim
> measured performance. Every forward-looking figure is a model-generated
> projection, clearly labelled as such.

---

## Quick Start (Interview / Demo)

Ten steps. Two terminals. Roughly 3–4 minutes.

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

# 5. Run the backend
python app.py
```

Backend is up at **http://localhost:5000** — health check:
<http://localhost:5000/api/health>

### Terminal 2 — Frontend

```bash
# 6. Open a second terminal, then activate the same venv
cd Middleware-Component-Enhance-Existing-Non-Agentic-Solutions-to-Agentic-AI-Frameworks
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # Linux / macOS

# 7. Enter the frontend directory
cd frontend

# 8. Install frontend dependencies
npm install

# 9. Start the Vite dev server
npm run dev

# 10. Open the app
#    http://localhost:5173
```

Open **<http://localhost:5173>** — the dashboard should show
`healthy` with your configured provider. Upload a workflow PDF and click
**Analyze Workflow**.

> **No Conda required.** Plain `python -m venv` only.

---

## LLM Providers

The backend supports two providers through a single abstraction layer
(`utils/llm_provider.py`). Agents never import a provider SDK directly, so
switching is a `.env` change only — no code changes.

| Provider | `LLM_PROVIDER` | API key variable | Default model |
|----------|----------------|------------------|---------------|
| Google Gemini (default) | `gemini` | `GEMINI_API_KEY` | `gemini-2.5-flash` |
| OpenRouter | `openrouter` | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL` (`openrouter/free`) |

```ini
# .env
LLM_PROVIDER=gemini            # or: openrouter

GEMINI_API_KEY=                # get from Google AI Studio
OPENROUTER_API_KEY=            # get from openrouter.ai
OPENROUTER_MODEL=openrouter/free
```

**Gemini** — Google AI Studio key, generous free tier subject to Google's
per-model rate limits (`429` when exceeded).

**OpenRouter** — one key, many models. The default `openrouter/free` uses
OpenRouter's currently available **free** model pool; free usage is subject
to OpenRouter's rate limits and model availability (including a daily cap).
Set `OPENROUTER_MODEL` to a specific model if you need a stable one.

If a run hits a provider limit, the API returns a structured error and the
frontend shows: *"LLM provider quota exceeded. Please try again when the
provider quota resets or switch provider."*

### ⚠️ Keep `.env` out of Git

`.env` contains real API keys. It is listed in `.gitignore` and **must never
be committed**.

- Never paste real keys into `README.md`, issues, screenshots or commits.
- `.env.example` is the committed template — it holds **empty** placeholders only.
- If a key is ever committed, **revoke and rotate it** immediately.

---

## API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/api/health` | Service + provider status (no secrets) |
| POST | `/api/documents/upload` | Upload PDF/TXT → `[{name, content}]` |
| POST | `/api/transform` | Full 7-stage pipeline → structured report |
| POST | `/api/report` | One HTML report section from pipeline payload |
| POST | `/api/analyze/parse` | Stage 1 — Parsing |
| POST | `/api/analyze/content` | Stage 2 — Content analysis |
| POST | `/api/analyze/patterns` | Stage 3 — Pattern recognition (needs `analysis`) |
| POST | `/api/analyze/framework` | Stage 4 — Agent mapping (needs `analysis`) |
| POST | `/api/analyze/simulate` | Stage 5 — Impact estimate (needs `framework`) |
| POST | `/api/analyze/roadmap` | Stage 6 — Roadmap (needs `framework`) |
| GET | `/api/admin/overview` | Optional: DB stats (requires PostgreSQL) |
| GET | `/api/admin/projects` | Optional: persisted projects |
| GET | `/api/admin/projects/<id>` | Optional: one project + sections |

### Error shape

```json
{ "success": false, "error": "description", "stage": "parsing" }
```

Stages: `validation`, `parsing`, `knowledge_analysis`, `pattern_recognition`,
`agent_mapping`, `scenario_estimation`, `roadmap`, `report`, `database`,
`routing`.

### Example

```bash
# Health
curl http://localhost:5000/api/health

# Upload a document
curl -F "files=@order_sop.pdf" http://localhost:5000/api/documents/upload

# Run the whole pipeline (multipart)
curl -F "files=@order_sop.pdf" http://localhost:5000/api/transform
```

`/api/transform` also accepts JSON:

```bash
curl -X POST http://localhost:5000/api/transform \
  -H "Content-Type: application/json" \
  -d '{"company_name":"Acme","documents":[{"name":"order_sop.pdf","content":"<text>"}]}'
```

Response (abridged):

```json
{
  "success": true,
  "provider": { "provider": "gemini", "model": "gemini-2.5-flash", "api_key_configured": true },
  "data": {
    "parse":       { "primary_domain": "Order-to-Cash", "summary": "..." },
    "analysis":    { "processes": [], "inefficiencies": [], "bottlenecks": [] },
    "patterns":    { "patterns": [], "estimated_impact_metrics": {} },
    "framework":   { "agents": [], "tools_required": [], "human_oversight": [] },
    "simulation":  { "scenario": {}, "projected_impact": {}, "limitations": [] },
    "roadmap":     { "phases": [], "risks": [], "projected_roi": {} },
    "report":      { "executive_summary": {}, "sections": [], "html": "<article>...</article>" }
  },
  "project_id": null
}
```

---

## Frontend (React + Vite)

A professional operator console for the backend API.

**Stack:** React 18, Vite 6, JavaScript (JSX), plain modern CSS (no UI
framework), dev-server proxy for CORS-free API calls.

### Screens

| Screen | What it shows |
|--------|---------------|
| **Dashboard** | Service health, provider/model, pipeline overview, headline stats |
| **Upload Workflow** | Drag & drop PDF/TXT, selected filename, **Analyze Workflow**, loading + error states |
| **Pipeline** | 7 stages as `Pending → Processing → Completed / Failed`, with progress rail |
| **Analysis Results** | Processes, inefficiencies, bottlenecks, patterns, tools, workflow relationships, human-in-the-loop controls, implementation requirements, projected impact |
| **Proposed Agents** | Per agent: name, responsibility, tools, inputs, outputs, human oversight |
| **Roadmap** | Phases as a visual timeline + ROI cards, risks, success criteria |
| **Final Report** | The backend-generated HTML report, rendered in-panel |

Also included: sidebar navigation, dashboard header with live status badges,
card grid, responsive layout, loading/error states.

### Frontend dev server

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Other scripts:

```bash
npm run build      # production build → frontend/dist
npm run preview    # preview the production build on :4173
```

### Backend communication

- Vite proxies `/api` → `http://127.0.0.1:5000` (`frontend/vite.config.js`),
  so no CORS configuration is needed in the browser.
- The Flask backend also enables `flask-cors` globally, so direct calls to
  `http://localhost:5000` work too.
- Override the backend target with `VITE_API_BASE` if it moves.

### Pipeline status is real, not animated

The UI calls the backend's individual stage endpoints in sequence —
`/api/analyze/parse` → `content` → `patterns` → `framework` → `simulate`
→ `roadmap` → `/api/report`. Each stage's status reflects an actual HTTP
response, and the pipeline halts at whichever stage fails (e.g. a provider
`429`). These are the same endpoints `/api/transform` chains internally.

---

## Problem / Solution

**Problem.** Most organisations run non-agentic workflows: documents arrive
by email, people re-key data between systems, approvals move serially through
inboxes, reporting is assembled by hand. Teams want agentic AI, but rarely
know *which* steps should become agents, what tools those agents need, where
humans must stay in the loop, or what a phased rollout looks like — and they
need it grounded in their own documents, not a generic blog post.

**Solution.** Feed in a description of an existing system (typically an SOP as
PDF/TXT) and the pipeline produces a proposed agentic architecture, a
scenario-based impact estimate, a transformation roadmap and a final report.

---

## Architecture

```
Non-Agentic System
      ↓
Document / Workflow Input        (PDF / TXT upload or JSON documents)
      ↓
Parsing                          agents/parsing_agent.py
      ↓
Knowledge / Content Analysis     agents/knowledge_agent.py
      ↓
Pattern Recognition              agents/pattern_agent.py
      ↓
Agent Mapping                    agents/mapping_agent.py
      ↓
Scenario / Impact Estimation     agents/simulation_agent.py
      ↓
Transformation Roadmap           agents/roadmap_agent.py
      ↓
Final Report                     agents/llm_report_agent.py
      ↓
React/Vite Console               frontend/  →  http://localhost:5173
```

Every agent talks to exactly one place: `utils/llm_provider.py`.

```
Agent → LLM Provider Layer → Gemini  or  OpenRouter
```

---

## Report Provenance

Every report section is tagged:

| Tag | Meaning |
|-----|---------|
| `actual_input_analysis` | Derived from the documents you supplied |
| `llm_generated_proposal` | LLM-generated design proposal based on that analysis |
| `llm_generated_projection` | LLM-generated projection/estimate — **not** a measurement |

---

## Tech Stack

**Backend**
- Python 3, Flask, Flask-CORS
- PyPDF2 (PDF text extraction), python-dotenv, requests
- psycopg2 (optional — PostgreSQL report persistence)
- pytest (tests)

**Frontend**
- React 18, Vite 6, JavaScript/JSX
- Plain modern CSS (no Tailwind/UI kit required)

No vector database, no message queue, no Kubernetes, no authentication layer.

---

## Testing

```bash
# Backend suite (no API key / paid call needed — LLM transport is mocked)
python -m pytest tests -q

# Frontend production build (catches syntax/import errors)
cd frontend && npm run build
```

Backend coverage: health, provider selection, invalid provider, missing API
key, document parsing (including a generated PDF), orchestration, report
generation, error shapes, and both provider transports.

---

## Project Structure

```
├── app.py                      # Flask entry point + all API routes
├── requirements.txt
├── README.md
├── .env.example                # committed template (empty placeholders)
├── .gitignore                  # ignores .env, .venv/, __pycache__/, logs
├── ruff.toml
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
├── utils/
│   ├── llm_provider.py         # gemini / openrouter abstraction
│   └── db_postgres.py          # optional persistence
│
├── admin_api.py                # optional read-only /api/admin/* endpoints
├── tests/                      # pytest suite (mocked LLM)
├── archive/                    # previous app versions (app1/2/3, dead modules)
│
└── frontend/                   # React + Vite console
    ├── package.json
    ├── vite.config.js          # dev server + /api proxy → :5000
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx             # layout, routing, pipeline state
        ├── api.js              # API client + stage sequencing
        ├── styles.css
        └── components/
            ├── Sidebar.jsx
            ├── Dashboard.jsx
            ├── Upload.jsx
            ├── Pipeline.jsx
            ├── AnalysisResults.jsx
            ├── AgentCards.jsx
            ├── RoadmapTimeline.jsx
            └── ReportPanel.jsx
```

---

## Limitations

- **All impact values are projected, model-generated estimates** for the
  described scenario — not empirical benchmarks, measured results or
  financial forecasts. ROI figures are labelled `projected_roi`.
- The proposed architecture, agents, tools and roadmap are design
  suggestions produced from the supplied documents — they have not been
  implemented.
- Analysis quality depends on the clarity of the input document; scanned
  or image-only PDFs with no text layer cannot be parsed.
- Free-tier provider usage (Gemini free tier, OpenRouter free models) is
  subject to the provider's rate limits, daily caps and model availability.
- The Flask development server is intended for local demos; use a WSGI
  server for deployment.

---

## Troubleshooting

| Symptom | Fix |
|---------|-----|
| `ruff` not recognized in `.venv` | `ruff` is not in `requirements.txt`; use the system install (`python -m ruff check .`) or `pip install ruff` |
| Frontend shows "backend offline" | Start the backend: `python app.py` (port 5000) |
| `429` / "quota exceeded" | Provider free-tier limit reached — wait for reset or switch `LLM_PROVIDER` in `.env` |
| `Missing API key` | Set `GEMINI_API_KEY` or `OPENROUTER_API_KEY` in `.env` |
| `Invalid LLM_PROVIDER` | Use `gemini` or `openrouter` only |
| PDF upload → `422` | PDF has no extractable text layer (scanned/image PDF) |
| Port already in use | Change `PORT` in `.env` (backend) or stop the other Vite instance |

---

## Future Improvements

- Streaming responses for long documents
- Additional document formats (DOCX)
- Export the final report to Markdown/PDF
