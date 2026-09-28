"""Stage 5 - Scenario / impact estimation agent.

Runs a scenario estimate for the proposed agentic architecture. Every value
produced here is a model-generated projection for the given scenario - it is
NOT an experimentally measured benchmark. Provider independent.
"""

import json

from utils import llm_provider
from utils.rag import context_block


def simulate_agents(framework, document_count, retrieved_context=""):
    prompt = f"""Estimate the impact of this proposed AI agent system handling
{document_count} document types:

Framework: {json.dumps(framework, indent=2, default=str)}
Retrieved context (may be empty):
{context_block(retrieved_context)}
This is a SCENARIO ESTIMATE, not a measurement. Return ONLY valid JSON (no markdown):
{{
  "scenario": {{
    "description": "what is being estimated",
    "assumptions": ["assumption1", "assumption2"]
  }},
  "projected_impact": {{
    "projected_automation_coverage": "share of steps the agents could handle",
    "estimated_time_reduction": "estimated reduction versus the current workflow",
    "estimated_cost_impact": "estimated cost effect",
    "projected_throughput_change": "estimated change in documents handled per period"
  }},
  "agent_interactions_estimate": {{
    "estimated_interactions": 50,
    "estimated_successful_handoffs": 47,
    "escalation_points": ["when a human must step in"],
    "most_active_agent": "Document Parser Agent"
  }},
  "limitations": ["why these numbers are uncertain"]
}}

Rules:
- Label every number as an estimate derived from the framework above.
- Do not claim measured success rates, benchmarked accuracy or guaranteed savings.
- If there is no basis for a value, say "not estimable from the input"."""

    data = llm_provider.generate_json_object(prompt)

    return {
        "scenario": data.get("scenario") or {},
        "projected_impact": data.get("projected_impact") or {},
        "agent_interactions_estimate": data.get("agent_interactions_estimate") or {},
        "limitations": data.get("limitations") or [],
        "estimate_disclaimer": (
            "All values in this stage are projected, model-generated estimates "
            "for the described scenario. They are not empirical measurements."
        ),
    }
