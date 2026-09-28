"""Stage 6 - Transformation roadmap agent.

Produces a phased implementation roadmap for the proposed agentic system.
ROI figures are model-generated projections, not financial forecasts.
Provider independent.
"""

import json

from utils import llm_provider
from utils.rag import context_block


def generate_roadmap(framework, simulation, retrieved_context=""):
    prompt = f"""Create an implementation roadmap for this AI agent system:

Framework: {json.dumps(framework, indent=2, default=str)}
Scenario estimate: {json.dumps(simulation, indent=2, default=str)}
Retrieved context (may be empty):
{context_block(retrieved_context)}
Return ONLY valid JSON (no markdown):
{{
  "phases": [
    {{
      "name": "Phase 1",
      "title": "Foundation",
      "duration": "Weeks 1-4",
      "timeline": "4 weeks",
      "tasks": ["task1", "task2"],
      "milestones": ["milestone1"],
      "deliverables": ["deliverable1"]
    }}
  ],
  "risks": [
    {{
      "name": "Data Privacy",
      "title": "Data Privacy & Security",
      "severity": "High",
      "level": "Critical",
      "description": "risk description",
      "mitigation": "how to mitigate"
    }}
  ],
  "projected_roi": {{
    "initial_investment": "120",
    "annual_savings": "450",
    "breakeven_months": "3.2",
    "three_year_roi": "875",
    "basis": "model-generated estimate; not a financial forecast"
  }},
  "timeline": "16 weeks",
  "success_criteria": ["criteria1", "criteria2"]
}}"""

    data = llm_provider.generate_json_object(prompt)

    roi = data.get("projected_roi") or data.get("roi") or {}
    return {
        "phases": data.get("phases") or [],
        "risks": data.get("risks") or [],
        "projected_roi": {
            "initial_investment": roi.get("initial_investment", "not estimable"),
            "annual_savings": roi.get("annual_savings", "not estimable"),
            "breakeven_months": roi.get("breakeven_months", "not estimable"),
            "three_year_roi": roi.get("three_year_roi", "not estimable"),
            "basis": roi.get(
                "basis",
                "model-generated estimate; not a financial forecast",
            ),
        },
        "timeline": data.get("timeline") or "Unknown",
        "success_criteria": data.get("success_criteria") or [],
    }
