"""Digital twin: graph construction, simulation metrics and API surface."""

import pytest

from digital_twin import (
    ScenarioSpec,
    SimulationError,
    build_twin,
    default_scenarios,
    run_comparison,
    simulate,
)
from digital_twin.models import WorkflowGraph

ANALYSIS = {
    "processes": [
        {"name": "Ticket intake", "description": "Email triage",
         "manual_effort": "high"},
        {"name": "Ticket routing", "description": "Assign to queue",
         "manual_effort": "medium"},
    ],
    "inefficiencies": [{"issue": "Copy paste", "impact": "Slow",
                        "frequency": "daily"}],
    "bottlenecks": [{"location": "Escalation", "cause": "Manual review",
                     "delay_time": "2 days"}],
    "decision_patterns": [
        {"decision_type": "Priority", "current_method": "Manual review",
         "rules": "Severity based"},
    ],
}

FRAMEWORK = {
    "agents": [
        {"name": "Triage Agent", "role": "Reads tickets",
         "responsibilities": ["Classify tickets"]},
    ],
    "automation_opportunities": [
        {"task": "Ticket intake", "approach": "Triage Agent extraction",
         "human_in_the_loop": False},
    ],
}


def _twin(volume=100):
    return build_twin(
        ANALYSIS,
        FRAMEWORK,
        project_id="proj-test",
        company_name="Acme",
        parse={"primary_domain": "Customer Support"},
        volume_per_day=volume,
    )


# ---------------------------------------------------------------------------
# Graph construction
# ---------------------------------------------------------------------------

def test_twin_builds_baseline_and_agentic_graphs():
    baseline, agentic = _twin()

    assert isinstance(baseline, WorkflowGraph)
    assert baseline.project_id == "proj-test"
    assert baseline.label == "simulated"
    assert {node.kind for node in baseline.nodes} >= {"start", "end", "process"}
    assert baseline.edges, "graph must contain edges"
    assert baseline.node_ids()[0] == "start"
    assert any(node.kind == "decision" for node in baseline.nodes)

    automated = [n for n in agentic.nodes if not n.manual]
    assert automated, "agentic graph should automate at least one step"
    assert automated[0].agent_name == "Triage Agent"
    assert all(node.label == "simulated" for node in agentic.nodes)


def test_baseline_is_fully_manual():
    baseline, _ = _twin()
    manual = [n for n in baseline.nodes if n.kind not in ("start", "end")]
    assert all(node.manual for node in manual)


# ---------------------------------------------------------------------------
# Simulation
# ---------------------------------------------------------------------------

def test_agentic_scenario_improves_over_baseline():
    baseline_graph, agentic_graph = _twin()
    result = run_comparison(baseline_graph, agentic_graph)

    assert result["label"] == "simulated"
    assert result["baseline"]["label"] == "simulated"
    assert result["agentic"]["label"] == "simulated"
    assert result["baseline"]["automation_coverage_pct"] == 0.0
    assert result["agentic"]["automation_coverage_pct"] > 0.0
    assert result["agentic"]["manual_steps"] < result["baseline"]["manual_steps"]
    assert (result["agentic"]["processing_time_minutes"]
            <= result["baseline"]["processing_time_minutes"])
    assert result["agentic"]["operational_effort_hours_per_day"] < (
        result["baseline"]["operational_effort_hours_per_day"]
    )
    assert "not measured" in result["projection_label"] or (
        "not" in result["projection_label"]
    )
    assert {delta["label"] for delta in result["deltas"]} == {"simulated"}
    assert any(
        delta["metric"] == "processing_time_minutes"
        and delta["direction"] == "improvement"
        for delta in result["deltas"]
    )


def test_simulation_metrics_are_labelled_and_derived():
    baseline_graph, _ = _twin()
    spec = default_scenarios()["baseline"]
    result = simulate(baseline_graph, spec)

    metrics = result.metrics
    assert metrics.label == "simulated"
    assert metrics.scenario_kind == "baseline"
    assert metrics.processing_time_minutes > 0
    assert metrics.throughput_cases_per_day > 0
    assert metrics.human_intervention_points == metrics.manual_steps
    assert result.node_results


def test_simulation_rejects_invalid_parameters():
    baseline_graph, _ = _twin()

    with pytest.raises(SimulationError):
        simulate(baseline_graph, ScenarioSpec(name="bad", volume_per_day=0))

    with pytest.raises(SimulationError):
        simulate(baseline_graph, ScenarioSpec(name="bad", speedup_factor=0))

    with pytest.raises(SimulationError):
        run_comparison(baseline_graph, _twin()[1], {"baseline": default_scenarios()["baseline"]})


def test_simulation_rejects_empty_graph():
    empty = WorkflowGraph(project_id="p", nodes=[], edges=[])
    with pytest.raises(SimulationError):
        simulate(empty, default_scenarios()["baseline"])


def test_simulation_rejects_cycle():
    from digital_twin.models import TaskNode, WorkflowEdge

    cyclic = WorkflowGraph(
        project_id="p",
        nodes=[
            TaskNode(id="start", name="Start", kind="start"),
            TaskNode(id="a", name="A"),
            TaskNode(id="b", name="B"),
        ],
        edges=[
            WorkflowEdge(source="start", target="a"),
            WorkflowEdge(source="a", target="b"),
            WorkflowEdge(source="b", target="a"),
        ],
    )
    with pytest.raises(SimulationError):
        simulate(cyclic, default_scenarios()["baseline"])


# ---------------------------------------------------------------------------
# API surface
# ---------------------------------------------------------------------------

def test_digital_twin_create_endpoint(client):
    response = client.post(
        "/api/digital-twin/create",
        json={
            "analysis": ANALYSIS,
            "framework": FRAMEWORK,
            "parse": {"primary_domain": "Customer Support"},
            "company_name": "Acme",
        },
    )
    payload = response.json()

    assert response.status_code == 200
    assert payload["success"] is True
    assert payload["label"] == "simulated"
    assert payload["project_id"]
    assert payload["twin"]["baseline"]["label"] == "simulated"
    assert payload["simulation"]["deltas"]

    fetched = client.get(f"/api/digital-twin/{payload['project_id']}")
    fetched_payload = fetched.json()
    assert fetched.status_code == 200
    assert fetched_payload["simulation"]["agentic"]["automated_steps"] > 0


def test_digital_twin_create_requires_analysis(client):
    response = client.post("/api/digital-twin/create", json={})
    payload = response.json()

    assert response.status_code == 400
    assert payload["success"] is False
    assert payload["stage"] == "validation"


def test_digital_twin_rejects_invalid_volume(client):
    response = client.post(
        "/api/digital-twin/create",
        json={"analysis": ANALYSIS, "volume_per_day": -5},
    )
    payload = response.json()

    assert response.status_code == 400
    assert "volume_per_day" in payload["error"]


def test_digital_twin_simulate_endpoint(client):
    created = client.post(
        "/api/digital-twin/create",
        json={"analysis": ANALYSIS, "framework": FRAMEWORK},
    ).json()

    response = client.post(
        "/api/digital-twin/simulate",
        json={"project_id": created["project_id"],
              "scenarios": {"baseline": {}, "agentic": {}}},
    )
    payload = response.json()

    assert response.status_code == 200
    assert payload["label"] == "simulated"
    assert payload["simulation"]["baseline"]["scenario_kind"] == "baseline"
    assert payload["simulation"]["agentic"]["scenario_kind"] == "agentic"


def test_digital_twin_simulate_requires_input(client):
    response = client.post("/api/digital-twin/simulate", json={})
    payload = response.json()

    assert response.status_code == 400
    assert payload["success"] is False
    assert payload["stage"] == "validation"


def test_digital_twin_unknown_project_returns_404(client):
    response = client.get("/api/digital-twin/does-not-exist")
    payload = response.json()

    assert response.status_code == 404
    assert payload["success"] is False
