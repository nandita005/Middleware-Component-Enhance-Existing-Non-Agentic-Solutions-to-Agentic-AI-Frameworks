"""Stage 4 - Agentic architecture mapping agent.

Maps the analyzed non-agentic workflow onto a proposed agentic architecture:
candidate agents, responsibilities, required tools, workflow relationships,
collaboration model, human-in-the-loop points and implementation requirements.
Provider independent.
"""

import json

from utils import llm_provider
from utils.rag import context_block


def map_to_framework(patterns, analysis, retrieved_context=""):
    prompt = f"""Design an AI agent system for this workflow.

Patterns: {json.dumps(patterns, indent=2, default=str)}
Analysis: {json.dumps(analysis, indent=2, default=str)}
Retrieved context (may be empty):
{context_block(retrieved_context)}
Return ONLY valid JSON (no markdown):
{{
  "agents": [
    {{
      "name": "Agent Name",
      "role": "Primary Role",
      "icon": "emoji",
      "description": "what it does",
      "responsibilities": ["task1", "task2"],
      "tools": ["tool1", "tool2"],
      "goal": "primary objective",
      "triggers": ["when to activate"]
    }}
  ],
  "tools_required": [
    {{"tool": "system/API/connector", "purpose": "why the agents need it"}}
  ],
  "workflow_relationships": [
    {{"from": "Agent A", "to": "Agent B", "interaction": "what is handed over"}}
  ],
  "collaboration_model": {{
    "workflow": "step-by-step agent interaction",
    "communication_pattern": "how agents coordinate",
    "handoff_points": ["point1", "point2"]
  }},
  "automation_opportunities": [
    {{"task": "task", "approach": "how the agents would handle it", "human_in_the_loop": true}}
  ],
  "human_oversight": ["oversight1", "oversight2"],
  "implementation_requirements": ["requirement1", "requirement2"]
}}

Rules:
- Derive every agent, tool and relationship from the supplied analysis only.
- Do not return scores or percentages for agents.
- Flag human_in_the_loop = true wherever a human must approve or review."""

    data = llm_provider.generate_json_object(prompt)

    agents = []
    for agent in data.get("agents") or []:
        if not isinstance(agent, dict):
            continue
        agents.append({
            "name": agent.get("name") or "Unnamed Agent",
            "role": agent.get("role") or "",
            "icon": agent.get("icon") or "🤖",
            "description": agent.get("description") or "",
            "responsibilities": agent.get("responsibilities") or [],
            "tools": agent.get("tools") or [],
            "goal": agent.get("goal") or "",
            "triggers": agent.get("triggers") or [],
        })

    return {
        "agents": agents,
        "tools_required": data.get("tools_required") or [],
        "workflow_relationships": data.get("workflow_relationships") or [],
        "collaboration_model": data.get("collaboration_model") or {},
        "automation_opportunities": data.get("automation_opportunities") or [],
        "human_oversight": data.get("human_oversight") or [],
        "implementation_requirements": data.get("implementation_requirements") or [],
        "note": "Proposed architecture is a model-generated design based on the "
                "supplied analysis; it has not been implemented or measured.",
    }
