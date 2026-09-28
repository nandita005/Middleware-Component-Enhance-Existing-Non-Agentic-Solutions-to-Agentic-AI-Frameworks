"""Stage 3 - Pattern recognition agent.

Detects recurring workflow patterns in the content analysis output.
Numbers returned here are rough estimates derived from the document text,
not measured benchmarks. Provider independent.
"""

import json

from utils import llm_provider
from utils.rag import context_block


def recognize_patterns(analysis, retrieved_context=""):
    prompt = f"""Based on this workflow analysis:
{json.dumps(analysis, indent=2, default=str)}

Retrieved context (may be empty):
{context_block(retrieved_context)}
Identify workflow patterns. Return ONLY valid JSON (no markdown):
{{
  "patterns": [
    {{
      "type": "repetitive_manual_task",
      "description": "what repeats",
      "frequency": "how often",
      "time_cost": "time spent"
    }}
  ],
  "severity_scores": {{
    "high_priority": ["issue1", "issue2"],
    "medium_priority": ["issue3"],
    "low_priority": ["issue4"]
  }},
  "estimated_impact_metrics": {{
    "time_waste_hours_per_month": 100,
    "error_rate_percentage": 15,
    "cost_per_month": 5000,
    "affected_employees": 10
  }}
}}

Rules:
- estimated_impact_metrics are rough estimates inferred from the input only.
  If the input gives no basis for a number, return 0 for that field.
- Never present them as measured or benchmarked values."""

    data = llm_provider.generate_json_object(prompt)

    severity = data.get("severity_scores") or {}
    impact = data.get("estimated_impact_metrics") or {}
    return {
        "patterns": data.get("patterns") or [],
        "severity_scores": {
            "high_priority": severity.get("high_priority") or [],
            "medium_priority": severity.get("medium_priority") or [],
            "low_priority": severity.get("low_priority") or [],
        },
        "estimated_impact_metrics": {
            "time_waste_hours_per_month": impact.get("time_waste_hours_per_month", 0),
            "error_rate_percentage": impact.get("error_rate_percentage", 0),
            "cost_per_month": impact.get("cost_per_month", 0),
            "affected_employees": impact.get("affected_employees", 0),
        },
        "estimate_disclaimer": (
            "impact_metrics are model-generated estimates inferred from the "
            "supplied analysis, not measured values."
        ),
    }
