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


def test_agents_are_provider_independent():
    forbidden = ("google.generativeai", "genai.", "import genai",
                 "weaviate", "openai", "groq", "cerebras", "ollama")
    for path in _python_files():
        if os.path.basename(path) in ("llm_provider.py", "conftest.py"):
            continue
        source = _read(path).lower()
        for token in forbidden:
            assert token not in source, (
                f"{path} references provider-specific code '{token}'"
            )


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


def test_requirements_do_not_include_removed_dependencies():
    requirements = _read(os.path.join(REPO_ROOT, "requirements.txt")).lower()
    for banned in ("weaviate", "google-generativeai", "openai", "groq",
                   "cerebras", "mistral"):
        assert banned not in requirements
    for required in ("flask", "flask-cors", "pypdf2", "python-dotenv",
                     "requests"):
        assert required in requirements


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
                "OPENROUTER_API_KEY=", "OPENROUTER_MODEL="):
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
