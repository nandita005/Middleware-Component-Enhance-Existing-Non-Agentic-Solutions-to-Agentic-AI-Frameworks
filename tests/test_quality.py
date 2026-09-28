import json
import os
import re

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

from helpers import make_pdf


def _read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def _python_files():
    skip = {"archive", "__pycache__", ".git", "tests"}
    for root, dirs, files in os.walk(REPO_ROOT):
        dirs[:] = [d for d in dirs if d not in skip]
        for name in files:
            if name.endswith(".py"):
                yield os.path.join(root, name)


def _agent_files():
    agents_dir = os.path.join(REPO_ROOT, "agents")
    for root, dirs, files in os.walk(agents_dir):
        dirs[:] = [d for d in dirs if d != "__pycache__"]
        for name in files:
            if name.endswith(".py"):
                yield os.path.join(root, name)


def test_agents_are_provider_independent():
    forbidden = ("google.generativeai", "genai.", "import genai",
                 "weaviate", "openai", "groq", "cerebras", "ollama")
    for path in _agent_files():
        source = _read(path).lower()
        for token in forbidden:
            assert token not in source, (
                f"{path} references provider-specific code '{token}'"
            )


def test_agents_accept_retrieved_context():
    """Every LLM stage must be able to take RAG context."""
    for path, signature in (
        ("knowledge_agent.py", "def analyze_content(documents, retrieved_context"),
        ("pattern_agent.py", "def recognize_patterns(analysis, retrieved_context"),
        ("mapping_agent.py", "def map_to_framework(patterns, analysis, retrieved_context"),
        ("simulation_agent.py", "def simulate_agents(framework, document_count, retrieved_context"),
        ("roadmap_agent.py", "def generate_roadmap(framework, simulation, retrieved_context"),
        ("llm_report_agent.py", "def generate_final_report(results: dict, retrieved_context"),
    ):
        source = _read(os.path.join(REPO_ROOT, "agents", path))
        assert signature in source, f"{path} does not accept retrieved_context"


def test_only_supported_providers_are_advertised():
    provider_source = _read(os.path.join(REPO_ROOT, "utils", "llm_provider.py"))
    assert '"gemini"' in provider_source
    assert '"openrouter"' in provider_source
    for banned in ("groq", "cerebras", "ollama", "openai"):
        assert f'"{banned}"' not in provider_source


def test_no_hardcoded_secret_patterns_in_source():
    pattern = re.compile(r"AIza[0-9A-Za-z_\-]{20,}|sk-[A-Za-z0-9]{20,}")
    for path in _python_files():
        source = _read(path)
        assert not pattern.search(source), f"possible API key in {path}"


def test_requirements_match_runtime_stack():
    requirements = _read(os.path.join(REPO_ROOT, "requirements.txt")).lower()
    for banned in ("flask", "flask-cors", "google-generativeai", "openai",
                   "groq", "cerebras", "mistral"):
        assert banned not in requirements, f"{banned} must not be installed"
    for required in ("fastapi", "uvicorn", "pypdf2", "python-dotenv",
                     "requests", "weaviate-client", "sqlalchemy", "pydantic",
                     "python-multipart", "psycopg2-binary", "pytest"):
        assert required in requirements, f"{required} is required"


def test_entry_point_is_fastapi():
    from app import app

    assert app.__class__.__name__ == "FastAPI"
    assert app.title.startswith("Agentic Transformation")


def test_digital_twin_package_is_complete():
    for module in ("__init__.py", "models.py", "engine.py", "scenarios.py",
                   "metrics.py"):
        path = os.path.join(REPO_ROOT, "digital_twin", module)
        assert os.path.exists(path), f"digital_twin/{module} is missing"


def test_gitignore_blocks_env_file():
    assert ".env" in _read(os.path.join(REPO_ROOT, ".gitignore"))


def test_pdf_extraction_from_bytes():
    from app import extract_text_from_pdf_bytes

    assert "Order intake SOP" in extract_text_from_pdf_bytes(
        make_pdf("Order intake SOP"))
    assert extract_text_from_pdf_bytes(b"not a pdf at all") == ""


def test_env_example_documents_required_variables():
    example = _read(os.path.join(REPO_ROOT, ".env.example"))
    for var in ("LLM_PROVIDER=", "LLM_MODEL=", "GEMINI_API_KEY=",
                "OPENROUTER_API_KEY=", "OPENROUTER_MODEL=",
                "WEAVIATE_URL=", "WEAVIATE_API_KEY=", "DATABASE_URL="):
        assert var in example


def test_generated_report_sections_have_titles():
    from agents.llm_report_agent import generate_final_report

    results = {
        "parse": {"primary_domain": "Order to Cash", "summary": "s"},
        "analysis": {"processes": [], "inefficiencies": [], "bottlenecks": [],
                     "decision_patterns": []},
        "patterns": {"patterns": []},
        "framework": {"agents": [], "tools_required": [],
                      "human_oversight": [], "automation_opportunities": [],
                      "implementation_requirements": []},
        "simulation": {"projected_impact": {}, "scenario": {},
                       "limitations": []},
        "roadmap": {"phases": [], "risks": [], "projected_roi": {}},
    }
    report = generate_final_report(results)

    titles = [section["title"] for section in report["sections"]]
    assert len(titles) == 13
    assert "1. Existing System Summary" in titles
    assert "10. Projected Impact" in titles
    assert "13. Risks and Limitations" in titles
    assert "<article" in report["html"]
    assert json.dumps(report["source_legend"])


def test_report_does_not_use_dummy_text():
    from agents.llm_report_agent import generate_final_report

    results = {
        "parse": {"primary_domain": "Healthcare Claims",
                  "summary": "Claims intake SOP"},
        "analysis": {"processes": [{"name": "Claims intake"}],
                     "inefficiencies": [], "bottlenecks": [],
                     "decision_patterns": []},
        "patterns": {"patterns": [{"type": "repetitive_manual_task"}]},
        "framework": {"agents": [{"name": "Claims Agent"}],
                      "tools_required": [], "human_oversight": [],
                      "automation_opportunities": [],
                      "implementation_requirements": []},
        "simulation": {"projected_impact": {}, "scenario": {},
                       "limitations": []},
        "roadmap": {"phases": [], "risks": [], "projected_roi": {}},
    }
    html = generate_final_report(results)["html"]

    assert "Healthcare Claims" in html
    assert "Claims intake" in html
    assert "sample LLM output" not in html
