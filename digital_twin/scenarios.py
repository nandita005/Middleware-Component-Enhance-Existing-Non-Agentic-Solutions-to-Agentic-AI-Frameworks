"""Scenario builders: baseline workflow graph and agentic twin graph."""

from __future__ import annotations

import uuid
from typing import Any

from digital_twin.models import ScenarioSpec, TaskNode, WorkflowEdge, WorkflowGraph

DEFAULT_VOLUME_PER_DAY = 100
DECISION_OK_PROBABILITY = 0.8
DECISION_EXCEPTION_PROBABILITY = 0.2

BASELINE_ASSUMPTIONS = [
    "Durations are estimated from the supplied analysis (not measured timings).",
    "Case volume defaults to 100 cases/day when not supplied.",
    "Decision branches use a default 0.80 / 0.20 split (estimate).",
    "Metrics are simulated values, never observed production statistics.",
]

AGENTIC_ASSUMPTIONS = [
    "Automated steps run at the scenario speedup factor (default 15% of baseline).",
    "Steps flagged human-in-the-loop keep a review fraction of the baseline duration.",
    "Agent lanes are modelled as parallel capacity (default 2 lanes).",
    "Metrics are simulated values, never observed production statistics.",
]


def default_scenarios(volume_per_day: int = DEFAULT_VOLUME_PER_DAY) -> dict[str, ScenarioSpec]:
    """Baseline (today) vs agentic (proposed) scenario pair."""
    return {
        "baseline": ScenarioSpec(
            name="Baseline (current workflow)",
            kind="baseline",
            volume_per_day=volume_per_day,
            working_minutes_per_day=480.0,
            parallel_lanes=1.0,
            speedup_factor=1.0,
            review_factor=1.0,
            review_minutes_per_case=0.0,
        ),
        "agentic": ScenarioSpec(
            name="Agentic (proposed)",
            kind="agentic",
            volume_per_day=volume_per_day,
            working_minutes_per_day=480.0,
            parallel_lanes=2.0,
            speedup_factor=0.15,
            review_factor=0.4,
            review_minutes_per_case=1.0,
        ),
    }


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _manual_effort_minutes(value: str) -> tuple[float, str]:
    text = (value or "").lower()
    for token, minutes in (("high", 20.0), ("medium", 10.0), ("low", 5.0)):
        if token in text:
            return minutes, "estimated_from_manual_effort"
    return 15.0, "default_estimate"


def _duration_from_time_text(value: str) -> tuple[float, str]:
    """Parse human durations such as ``2 days`` / ``3 hours`` / ``45 minutes``."""
    text = (value or "").lower()
    digits = [char for char in text if char.isdigit() or char == "."]
    if not digits:
        return 10.0, "default_estimate"
    try:
        amount = float("".join(digits))
    except ValueError:  # pragma: no cover - defensive
        return 10.0, "default_estimate"

    if "day" in text:
        return amount * 480.0, "parsed_from_source_delay"
    if "hour" in text or "hr" in text:
        return amount * 60.0, "parsed_from_source_delay"
    if "week" in text:
        return amount * 480.0 * 5.0, "parsed_from_source_delay"
    return amount, "parsed_from_source_delay"


def build_baseline_graph(
    analysis: dict[str, Any],
    parse: dict[str, Any] | None = None,
    *,
    project_id: str,
    company_name: str = "",
    documents: list[dict[str, Any]] | None = None,
) -> WorkflowGraph:
    """Build the "today" workflow graph from the knowledge-analysis payload."""
    analysis = analysis or {}
    parse = parse or {}
    volume = DEFAULT_VOLUME_PER_DAY

    nodes: list[TaskNode] = []
    sequence: list[TaskNode] = []

    for process in analysis.get("processes") or []:
        if not isinstance(process, dict):
            continue
        duration, source = _manual_effort_minutes(str(process.get("manual_effort", "")))
        sequence.append(
            TaskNode(
                id=_new_id("proc"),
                name=str(process.get("name") or "Unnamed process"),
                kind="process",
                description=str(process.get("description") or ""),
                actor_role="Operations",
                duration_minutes=duration,
                duration_source=source,
                volume_per_day=volume,
            )
        )

    for bottleneck in analysis.get("bottlenecks") or []:
        if not isinstance(bottleneck, dict):
            continue
        duration, source = _duration_from_time_text(
            str(bottleneck.get("delay_time") or "")
        )
        sequence.append(
            TaskNode(
                id=_new_id("delay"),
                name=str(bottleneck.get("location") or "Bottleneck"),
                kind="delay",
                description=str(bottleneck.get("cause") or ""),
                actor_role="Operations",
                duration_minutes=duration,
                duration_source=source,
                volume_per_day=volume,
            )
        )

    decisions = [
        item for item in (analysis.get("decision_patterns") or [])
        if isinstance(item, dict)
    ]
    step_count = len(sequence)
    for index, decision in enumerate(decisions):
        position = min(
            step_count, round((index + 1) * step_count / (len(decisions) + 1))
        )
        sequence.insert(
            position,
            TaskNode(
                id=_new_id("decision"),
                name=str(decision.get("decision_type") or "Decision"),
                kind="decision",
                description=str(decision.get("current_method") or ""),
                actor_role="Reviewer",
                duration_minutes=10.0,
                duration_source="default_estimate",
                volume_per_day=volume,
            ),
        )

    if not sequence:
        sequence.append(
            TaskNode(
                id=_new_id("proc"),
                name="Workflow handling",
                kind="process",
                duration_minutes=15.0,
                duration_source="default_estimate",
                volume_per_day=volume,
            )
        )

    edges: list[WorkflowEdge] = []
    start = TaskNode(
        id="start",
        name="Start",
        kind="start",
        duration_minutes=0.0,
        duration_source="structural",
        volume_per_day=volume,
    )
    end = TaskNode(
        id="end",
        name="End",
        kind="end",
        duration_minutes=0.0,
        duration_source="structural",
        volume_per_day=volume,
    )

    nodes = [start]
    sources: list[tuple[str, float]] = [(start.id, 1.0)]

    for item in sequence:
        if item.kind == "decision":
            nodes.append(item)
            for source_id, probability in sources:
                edges.append(
                    WorkflowEdge(
                        source=source_id,
                        target=item.id,
                        probability=probability,
                        probability_source="deterministic",
                    )
                )
            exception = TaskNode(
                id=_new_id("exception"),
                name=f"{item.name} - exception review",
                kind="exception",
                description="Rejected / escalated branch",
                actor_role="Reviewer",
                duration_minutes=item.duration_minutes * 2.0,
                duration_source="estimated_exception_branch",
                volume_per_day=volume,
            )
            nodes.append(exception)
            edges.append(
                WorkflowEdge(
                    source=item.id,
                    target=exception.id,
                    probability=DECISION_EXCEPTION_PROBABILITY,
                    probability_source="default_estimate",
                )
            )
            sources = [
                (item.id, DECISION_OK_PROBABILITY),
                (exception.id, 1.0),
            ]
        else:
            nodes.append(item)
            for source_id, probability in sources:
                edges.append(
                    WorkflowEdge(
                        source=source_id,
                        target=item.id,
                        probability=probability,
                        probability_source="deterministic",
                    )
                )
            sources = [(item.id, 1.0)]

    nodes.append(end)
    for source_id, probability in sources:
        edges.append(
            WorkflowEdge(
                source=source_id, target=end.id, probability=probability
            )
        )

    domain = str(parse.get("primary_domain") or "")
    if not domain and documents:
        domain = str(documents[0].get("name") or "")

    return WorkflowGraph(
        project_id=project_id,
        name=f"{company_name or 'Company'} workflow twin",
        domain=domain,
        company_name=company_name,
        nodes=nodes,
        edges=edges,
        actors=[str(entity) for entity in parse.get("key_entities") or []],
        decision_points=[
            node.name for node in nodes if node.kind == "decision"
        ],
        assumptions=list(BASELINE_ASSUMPTIONS),
    )


def _tokens(text: str) -> set[str]:
    return {token for token in "".join(
        ch.lower() if ch.isalnum() else " " for ch in (text or "")
    ).split() if len(token) > 2}


def _match_agent(opportunity: dict[str, Any], agents: list[dict[str, Any]]) -> str:
    approach = str(opportunity.get("approach") or "")
    for agent in agents:
        haystack = " ".join(
            [
                str(agent.get("name") or ""),
                str(agent.get("role") or ""),
                " ".join(str(r) for r in agent.get("responsibilities") or []),
                " ".join(str(t) for t in agent.get("triggers") or []),
            ]
        )
        if _tokens(approach) & _tokens(haystack):
            return str(agent.get("name") or "")
    if agents:
        return str(agents[0].get("name") or "")
    return ""


def build_agentic_graph(
    baseline: WorkflowGraph,
    framework: dict[str, Any] | None,
    *,
    volume_per_day: int = DEFAULT_VOLUME_PER_DAY,
) -> WorkflowGraph:
    """Clone the baseline graph and attach proposed agents to automatable steps."""
    framework = framework or {}
    agents = [a for a in (framework.get("agents") or []) if isinstance(a, dict)]
    opportunities = [
        o for o in (framework.get("automation_opportunities") or [])
        if isinstance(o, dict)
    ]

    graph = baseline.model_copy(deep=True)
    graph.assumptions = list(AGENTIC_ASSUMPTIONS)
    graph.name = f"{baseline.name} (agentic)"

    for node in graph.nodes:
        if node.kind in ("start", "end"):
            continue
        node.volume_per_day = volume_per_day
        for opportunity in opportunities:
            task_tokens = _tokens(
                f"{opportunity.get('task', '')} {opportunity.get('approach', '')}"
            )
            node_tokens = _tokens(f"{node.name} {node.description}")
            if task_tokens & node_tokens:
                node.manual = False
                node.automation_candidate = True
                node.agent_name = _match_agent(opportunity, agents)
                node.human_in_loop = bool(opportunity.get("human_in_the_loop"))
                if node.kind == "delay":
                    node.kind = "process"
                break

    return graph


def build_twin(
    analysis: dict[str, Any],
    framework: dict[str, Any] | None = None,
    *,
    project_id: str,
    company_name: str = "",
    parse: dict[str, Any] | None = None,
    documents: list[dict[str, Any]] | None = None,
    volume_per_day: int = DEFAULT_VOLUME_PER_DAY,
) -> tuple[WorkflowGraph, WorkflowGraph]:
    """Return the ``(baseline, agentic)`` graph pair for a project."""
    baseline = build_baseline_graph(
        analysis,
        parse,
        project_id=project_id,
        company_name=company_name,
        documents=documents,
    )
    agentic = build_agentic_graph(baseline, framework, volume_per_day=volume_per_day)
    return baseline, agentic
