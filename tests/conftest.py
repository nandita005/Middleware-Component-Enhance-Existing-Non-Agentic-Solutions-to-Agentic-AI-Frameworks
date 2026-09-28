import json
import os
import sys

import pytest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from utils import llm_provider

REAL_GENERATE_TEXT = llm_provider.generate_text

# ---------------------------------------------------------------------------
# Deterministic canned model output per pipeline stage (no paid API calls).
# ---------------------------------------------------------------------------

PARSE_OUTPUT = {
    "document_count": 1,
    "document_types": ["SOP"],
    "total_processes": 3,
    "key_entities": ["Orders", "Finance"],
    "primary_domain": "Order to Cash",
    "summary": "Internal SOP describing the manual order handling workflow.",
}

KNOWLEDGE_OUTPUT = {
    "processes": [
        {"name": "Order intake", "description": "Email intake",
         "manual_effort": "high"}
    ],
    "inefficiencies": [
        {"issue": "Manual re-keying", "impact": "Delays", "frequency": "daily"}
    ],
    "bottlenecks": [
        {"location": "Approval", "cause": "Serial review", "delay_time": "2 days"}
    ],
    "automation_opportunities": [
        {"task": "Data entry", "automation_potential": "high",
         "complexity": "easy"}
    ],
    "decision_patterns": [
        {"decision_type": "Credit check", "current_method": "Manual review",
         "rules": "Threshold based"}
    ],
}

PATTERN_OUTPUT = {
    "patterns": [
        {"type": "repetitive_manual_task", "description": "Re-keying orders",
         "frequency": "daily", "time_cost": "3 hours/day"}
    ],
    "severity_scores": {
        "high_priority": ["Manual re-keying"],
        "medium_priority": ["Serial approval"],
        "low_priority": [],
    },
    "estimated_impact_metrics": {
        "time_waste_hours_per_month": 60,
        "error_rate_percentage": 5,
        "cost_per_month": 1000,
        "affected_employees": 4,
    },
}

FRAMEWORK_OUTPUT = {
    "agents": [
        {
            "name": "Intake Agent",
            "role": "Reads inbound orders",
            "icon": "📥",
            "description": "Parses incoming order documents",
            "responsibilities": ["Extract order fields"],
            "tools": ["Mailbox connector"],
            "goal": "Normalise inbound orders",
            "triggers": ["New order email"],
        },
        {
            "name": "Approval Agent",
            "role": "Routes approvals",
            "icon": "✅",
            "description": "Checks rules and escalates exceptions",
            "responsibilities": ["Apply credit rules"],
            "tools": ["Rules service"],
            "goal": "Auto-approve routine cases",
            "triggers": ["Order normalised"],
        },
    ],
    "tools_required": [
        {"tool": "Mailbox connector", "purpose": "Read inbound orders"},
        {"tool": "ERP API", "purpose": "Write approved orders"},
    ],
    "workflow_relationships": [
        {"from": "Intake Agent", "to": "Approval Agent",
         "interaction": "Normalised order payload"},
    ],
    "collaboration_model": {
        "workflow": "Intake -> Approval -> ERP",
        "communication_pattern": "Sequential handoff with escalation",
        "handoff_points": ["Normalised order", "Exception queue"],
    },
    "automation_opportunities": [
        {"task": "Data entry", "approach": "Intake Agent extraction",
         "human_in_the_loop": False},
        {"task": "Credit approval", "approach": "Rules with escalation",
         "human_in_the_loop": True},
    ],
    "human_oversight": ["Review exception queue", "Audit approvals weekly"],
    "implementation_requirements": ["ERP sandbox access", "Rules ownership"],
}

SIMULATION_OUTPUT = {
    "scenario": {
        "description": "Order intake handled by two agents",
        "assumptions": ["Stable order volume", "Rules available"],
    },
    "projected_impact": {
        "projected_automation_coverage": "Most routine order steps",
        "estimated_time_reduction": "Reduced manual re-keying",
        "estimated_cost_impact": "Lower overtime for approvals",
        "projected_throughput_change": "More orders per analyst",
    },
    "agent_interactions_estimate": {
        "estimated_interactions": 50,
        "estimated_successful_handoffs": 47,
        "escalation_points": ["Credit exception"],
        "most_active_agent": "Intake Agent",
    },
    "limitations": ["Estimates depend on document quality"],
}

ROADMAP_OUTPUT = {
    "phases": [
        {"name": "Phase 1", "title": "Foundation", "duration": "Weeks 1-4",
         "timeline": "4 weeks", "tasks": ["Connector setup"],
         "milestones": ["Intake live"], "deliverables": ["Pilot"]},
    ],
    "risks": [
        {"name": "Data quality", "title": "Data Quality", "severity": "High",
         "level": "High", "description": "Messy inputs",
         "mitigation": "Validation rules"},
    ],
    "projected_roi": {
        "initial_investment": "80",
        "annual_savings": "200",
        "breakeven_months": "6",
        "three_year_roi": "400",
        "basis": "model-generated estimate; not a financial forecast",
    },
    "timeline": "16 weeks",
    "success_criteria": ["Pilot orders processed end to end"],
}


def fake_generate_text(prompt, **kwargs):
    """Return stage-appropriate JSON for any agent prompt."""
    if "business process analyst" in prompt:
        return json.dumps(KNOWLEDGE_OUTPUT)
    if "extract key information" in prompt:
        return json.dumps(PARSE_OUTPUT)
    if "Identify workflow patterns" in prompt:
        return json.dumps(PATTERN_OUTPUT)
    if "Design an AI agent system" in prompt:
        return json.dumps(FRAMEWORK_OUTPUT)
    if "SCENARIO ESTIMATE" in prompt:
        return json.dumps(SIMULATION_OUTPUT)
    if "implementation roadmap" in prompt:
        return json.dumps(ROADMAP_OUTPUT)
    if "concise executive summary" in prompt:
        return ("The documents describe a manual order-to-cash workflow. "
                "Projected impact values below are model-generated estimates.")
    if "HTML report fragment" in prompt:
        return "<h2>Section</h2><p>Generated from pipeline payload.</p>"
    raise AssertionError(f"Unexpected LLM prompt: {prompt[:120]}")


@pytest.fixture(autouse=True)
def stub_llm(monkeypatch):
    """Keep tests free of paid API calls and external services."""
    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "test-key-not-real")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("OPENROUTER_MODEL", "openrouter/free")
    monkeypatch.setenv("WEAVIATE_URL", "")
    monkeypatch.setenv("WEAVIATE_API_KEY", "")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setattr(llm_provider, "generate_text", fake_generate_text)

    from utils import vector_store

    vector_store._reset_status()
    yield
    vector_store._reset_status()


@pytest.fixture()
def real_llm(monkeypatch):
    """Restore the real provider implementation for provider-level tests."""
    monkeypatch.setattr(llm_provider, "generate_text", REAL_GENERATE_TEXT)
    return llm_provider


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from app import app

    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture()
def sample_document():
    return {
        "name": "order-sop.pdf",
        "content": (
            "Order to Cash SOP. Orders arrive by email, are re-keyed into the "
            "ERP, then routed for manual credit approval. Re-keying takes about "
            "3 hours per day and approvals take two days."
        ),
    }
