"""Deterministic digital-twin simulation engine.

The engine performs an expected-value walk over the workflow DAG (branch
probabilities are normalised per node) and derives queue, throughput and effort
figures from a simple, documented analytic model. Every output is labelled
``simulated`` and is never presented as an observed production metric.
"""

from __future__ import annotations

from typing import Any

from digital_twin.metrics import compare
from digital_twin.models import (
    ScenarioComparison,
    ScenarioResult,
    ScenarioSpec,
    SimulationMetrics,
    WorkflowGraph,
)


class SimulationError(ValueError):
    """Invalid simulation input; surfaces as a structured 400 response."""


def _validate_graph(graph: WorkflowGraph) -> None:
    if not graph or not graph.nodes:
        raise SimulationError("Digital twin graph is empty; nothing to simulate.")
    ids = set(graph.node_ids())
    if len(ids) != len(graph.nodes):
        raise SimulationError("Digital twin graph contains duplicate node ids.")
    for edge in graph.edges:
        if edge.source not in ids or edge.target not in ids:
            raise SimulationError(
                "Digital twin graph references an unknown node "
                f"({edge.source} -> {edge.target})."
            )
        if not (0.0 <= edge.probability <= 1.0):
            raise SimulationError(
                "Edge probability must be within [0, 1]."
            )
    if not any(node.kind == "start" for node in graph.nodes):
        raise SimulationError("Digital twin graph has no start node.")


def _order(graph: WorkflowGraph) -> list[str]:
    """Kahn topological order (raises when the graph contains a cycle)."""
    incoming: dict[str, int] = {node.id: 0 for node in graph.nodes}
    outgoing: dict[str, list[str]] = {node.id: [] for node in graph.nodes}
    for edge in graph.edges:
        if edge.target == edge.source:
            continue
        incoming[edge.target] = incoming.get(edge.target, 0) + 1
        outgoing.setdefault(edge.source, []).append(edge.target)

    queue = sorted([nid for nid, count in incoming.items() if count == 0])
    order: list[str] = []
    while queue:
        current = queue.pop(0)
        order.append(current)
        for target in outgoing.get(current, []):
            incoming[target] -= 1
            if incoming[target] == 0:
                queue.append(target)

    if len(order) != len(graph.nodes):
        raise SimulationError("Digital twin graph contains a cycle.")
    return order


def effective_duration(node, spec: ScenarioSpec) -> float:
    """Baseline keeps the estimated duration; agentic applies speedup rules."""
    base = max(0.0, float(node.duration_minutes))
    if spec.kind == "baseline" or node.manual or node.kind in ("start", "end"):
        return base

    if node.human_in_loop:
        duration = base * spec.review_factor
        duration += spec.review_minutes_per_case
    else:
        duration = base * spec.speedup_factor
    return max(0.1, duration)


def _expected_durations(
    graph: WorkflowGraph, spec: ScenarioSpec
) -> tuple[dict[str, float], str]:
    order = _order(graph)
    durations = {
        node.id: effective_duration(node, spec) for node in graph.nodes
    }
    outgoing: dict[str, list] = {node.id: [] for node in graph.nodes}
    for edge in graph.edges:
        outgoing.setdefault(edge.source, []).append(edge)

    expected: dict[str, float] = {node_id: 0.0 for node_id in durations}
    start_id = next(
        (node.id for node in graph.nodes if node.kind == "start"), order[0]
    )

    for node_id in reversed(order):
        edges = outgoing.get(node_id, [])
        if not edges:
            expected[node_id] = durations[node_id]
            continue
        total_probability = sum(edge.probability for edge in edges)
        if total_probability <= 0:
            total_probability = float(len(edges))
            successor_value = sum(
                expected.get(edge.target, 0.0) for edge in edges
            ) / len(edges)
            expected[node_id] = durations[node_id] + successor_value
            continue
        successor_value = sum(
            (edge.probability / total_probability) * expected.get(edge.target, 0.0)
            for edge in edges
        )
        expected[node_id] = durations[node_id] + successor_value

    return expected, start_id


def simulate(graph: WorkflowGraph, spec: ScenarioSpec) -> ScenarioResult:
    """Run one scenario over the twin graph and return labelled metrics."""
    _validate_graph(graph)
    try:
        spec.validate_params()
    except ValueError as exc:
        raise SimulationError(str(exc)) from exc

    expected, start_id = _expected_durations(graph, spec)
    processing_time = round(expected.get(start_id, 0.0), 2)

    volume = spec.volume_per_day
    capacity_minutes = spec.working_minutes_per_day * spec.parallel_lanes
    demand_minutes = processing_time * volume
    queue_wait = max(0.0, (demand_minutes - capacity_minutes) / max(volume, 1))
    throughput = min(
        float(volume),
        (capacity_minutes / processing_time) if processing_time > 0 else float(volume),
    )

    node_results: list[dict[str, Any]] = []
    manual_steps = 0
    automated_steps = 0
    human_points = 0
    effort_minutes = 0.0

    for node in graph.nodes:
        if node.kind in ("start", "end"):
            node_results.append(
                {
                    "id": node.id,
                    "name": node.name,
                    "kind": node.kind,
                    "automated": False,
                    "agent_name": "",
                    "duration_minutes": 0.0,
                    "label": "simulated",
                }
            )
            continue
        duration = round(effective_duration(node, spec), 2)
        automated = (spec.kind == "agentic") and (not node.manual)
        manual_steps += 0 if automated else 1
        automated_steps += 1 if automated else 0
        if automated and node.human_in_loop:
            human_points += 1
            effort_minutes += spec.review_minutes_per_case * volume
        elif not automated:
            human_points += 1
            effort_minutes += node.duration_minutes * volume
        node_results.append(
            {
                "id": node.id,
                "name": node.name,
                "kind": node.kind,
                "automated": automated,
                "agent_name": node.agent_name if automated else "",
                "human_in_loop": bool(node.human_in_loop),
                "duration_minutes": duration,
                "label": "simulated",
            }
        )

    tracked_steps = max(1, manual_steps + automated_steps)
    coverage = round(automated_steps / tracked_steps * 100.0, 2)

    assumptions = list(graph.assumptions)
    assumptions.append(
        f"Scenario '{spec.name}': volume={volume}/day, "
        f"lanes={spec.parallel_lanes}, speedup={spec.speedup_factor}."
    )

    metrics = SimulationMetrics(
        scenario=spec.name,
        scenario_kind=spec.kind,
        processing_time_minutes=processing_time,
        expected_queue_wait_minutes=round(queue_wait, 2),
        manual_steps=manual_steps,
        automated_steps=automated_steps,
        automation_coverage_pct=coverage,
        human_intervention_points=human_points,
        throughput_cases_per_day=round(throughput, 2),
        operational_effort_hours_per_day=round(effort_minutes / 60.0, 2),
        assumptions=assumptions,
        label="simulated",
    )
    return ScenarioResult(spec=spec, metrics=metrics, node_results=node_results)


def run_comparison(
    baseline_graph: WorkflowGraph,
    agentic_graph: WorkflowGraph,
    specs: dict[str, ScenarioSpec] | None = None,
) -> dict[str, Any]:
    """Simulate baseline and agentic scenarios and compare them."""
    from digital_twin.scenarios import default_scenarios

    specs = specs or default_scenarios()
    if "baseline" not in specs or "agentic" not in specs:
        raise SimulationError(
            "Simulation requires both 'baseline' and 'agentic' scenarios."
        )

    baseline = simulate(baseline_graph, specs["baseline"])
    agentic = simulate(agentic_graph, specs["agentic"])
    deltas = compare(baseline.metrics, agentic.metrics)
    assumptions = list(dict.fromkeys(
        baseline.metrics.assumptions + agentic.metrics.assumptions
    ))

    comparison = ScenarioComparison(
        baseline=baseline.metrics,
        agentic=agentic.metrics,
        deltas=deltas,
        assumptions=assumptions,
    )
    return {
        "label": "simulated",
        "baseline": baseline.metrics.model_dump(),
        "agentic": agentic.metrics.model_dump(),
        "deltas": [delta.model_dump() for delta in deltas],
        "assumptions": assumptions,
        "projection_label": comparison.projection_label,
        "baseline_nodes": baseline.node_results,
        "agentic_nodes": agentic.node_results,
    }
