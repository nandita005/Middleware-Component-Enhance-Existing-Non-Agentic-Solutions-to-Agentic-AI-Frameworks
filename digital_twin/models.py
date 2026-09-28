"""Digital twin models: workflow graph + simulated scenario metrics."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

SimulatedLabel = Literal["simulated", "projected"]


class TaskNode(BaseModel):
    id: str
    name: str
    kind: str = "process"
    description: str = ""
    actor_role: str = ""
    duration_minutes: float = 15.0
    duration_source: str = "default_estimate"
    volume_per_day: int = 100
    manual: bool = True
    automation_candidate: bool = False
    agent_name: str = ""
    human_in_loop: bool = False
    label: SimulatedLabel = "simulated"


class WorkflowEdge(BaseModel):
    source: str
    target: str
    probability: float = 1.0
    probability_source: str = "deterministic"


class WorkflowGraph(BaseModel):
    project_id: str
    name: str = "Workflow twin"
    domain: str = ""
    company_name: str = ""
    nodes: list[TaskNode] = Field(default_factory=list)
    edges: list[WorkflowEdge] = Field(default_factory=list)
    actors: list[str] = Field(default_factory=list)
    decision_points: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    label: SimulatedLabel = "simulated"

    def node_ids(self) -> list[str]:
        return [node.id for node in self.nodes]


class ScenarioSpec(BaseModel):
    name: str
    kind: Literal["baseline", "agentic"] = "baseline"
    volume_per_day: int = 100
    working_minutes_per_day: float = 480.0
    parallel_lanes: float = 1.0
    speedup_factor: float = 1.0
    review_factor: float = 1.0
    review_minutes_per_case: float = 0.0

    def validate_params(self) -> None:
        if self.volume_per_day <= 0:
            raise ValueError("volume_per_day must be a positive integer")
        if self.working_minutes_per_day <= 0:
            raise ValueError("working_minutes_per_day must be greater than 0")
        if self.parallel_lanes <= 0:
            raise ValueError("parallel_lanes must be greater than 0")
        if not (0 < self.speedup_factor <= 1):
            raise ValueError("speedup_factor must be within (0, 1]")
        if not (0 < self.review_factor <= 1):
            raise ValueError("review_factor must be within (0, 1]")
        if self.review_minutes_per_case < 0:
            raise ValueError("review_minutes_per_case cannot be negative")


class SimulationMetrics(BaseModel):
    scenario: str
    scenario_kind: str
    processing_time_minutes: float
    expected_queue_wait_minutes: float
    manual_steps: int
    automated_steps: int
    automation_coverage_pct: float
    human_intervention_points: int
    throughput_cases_per_day: float
    operational_effort_hours_per_day: float
    assumptions: list[str] = Field(default_factory=list)
    label: SimulatedLabel = "simulated"


class ScenarioResult(BaseModel):
    spec: ScenarioSpec
    metrics: SimulationMetrics
    node_results: list[dict] = Field(default_factory=list)


class MetricDelta(BaseModel):
    metric: str
    baseline: float
    agentic: float
    absolute_change: float
    percent_change: float
    direction: Literal["improvement", "regression", "neutral"]
    label: SimulatedLabel = "simulated"


class ScenarioComparison(BaseModel):
    baseline: SimulationMetrics
    agentic: SimulationMetrics
    deltas: list[MetricDelta] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    label: SimulatedLabel = "simulated"
    projection_label: str = (
        "All values below are simulated/projection outputs of the local "
        "digital-twin model. They are not measured production results."
    )
