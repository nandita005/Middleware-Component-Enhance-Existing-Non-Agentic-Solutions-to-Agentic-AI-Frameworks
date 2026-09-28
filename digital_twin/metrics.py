"""Metric aggregation and baseline-vs-agentic comparison labelling."""

from __future__ import annotations

from digital_twin.models import MetricDelta, SimulationMetrics

HIGHER_IS_BETTER = {
    "throughput_cases_per_day",
    "automation_coverage_pct",
    "automated_steps",
}
LOWER_IS_BETTER = {
    "processing_time_minutes",
    "expected_queue_wait_minutes",
    "manual_steps",
    "operational_effort_hours_per_day",
    "human_intervention_points",
}


def _direction(metric: str, change: float) -> str:
    if abs(change) < 1e-9:
        return "neutral"
    if metric in HIGHER_IS_BETTER:
        return "improvement" if change > 0 else "regression"
    if metric in LOWER_IS_BETTER:
        return "improvement" if change < 0 else "regression"
    return "neutral"


def compare(baseline: SimulationMetrics, agentic: SimulationMetrics) -> list[MetricDelta]:
    """Numeric deltas between two simulated metric sets (labelled 'simulated')."""
    deltas: list[MetricDelta] = []
    metrics = [
        "processing_time_minutes",
        "expected_queue_wait_minutes",
        "manual_steps",
        "automated_steps",
        "automation_coverage_pct",
        "human_intervention_points",
        "throughput_cases_per_day",
        "operational_effort_hours_per_day",
    ]
    for metric in metrics:
        before = float(getattr(baseline, metric))
        after = float(getattr(agentic, metric))
        change = after - before
        percent = (change / before * 100.0) if abs(before) > 1e-9 else 0.0
        deltas.append(
            MetricDelta(
                metric=metric,
                baseline=round(before, 2),
                agentic=round(after, 2),
                absolute_change=round(change, 2),
                percent_change=round(percent, 2),
                direction=_direction(metric, change),
                label="simulated",
            )
        )
    return deltas


def summarise(comparison_payload: dict) -> str:
    """Short human-readable headline for the report (explicitly simulated)."""
    deltas = {
        item["metric"]: item for item in comparison_payload.get("deltas", [])
    }
    time_delta = deltas.get("processing_time_minutes", {})
    coverage = deltas.get("automation_coverage_pct", {})
    return (
        "Digital-twin simulation (simulated, not measured): per-case processing "
        f"time {time_delta.get('baseline')} -> {time_delta.get('agentic')} min "
        f"({time_delta.get('percent_change')}%), automation coverage "
        f"{coverage.get('baseline')}% -> {coverage.get('agentic')}%."
    )
