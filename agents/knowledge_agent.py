"""Stage 2 - Knowledge / content analysis agent.

Analyzes the parsed documents for processes, inefficiencies, bottlenecks,
automation opportunities and decision patterns. Provider independent.
"""

from utils import llm_provider
from utils.rag import context_block


def analyze_content(documents, retrieved_context=""):
    combined_content = "\n\n---\n\n".join([
        f"File: {doc.get('name', 'document')}\n"
        f"Content: {str(doc.get('content', ''))[:3000]}"
        for doc in documents
    ])

    rag_block = context_block(retrieved_context)

    prompt = f"""You are an expert business process analyst. Analyze these documents:

{combined_content}
{rag_block}
Base every statement on the document text above. Do not invent numbers that the
documents do not support. Use qualitative values (high/medium/low) instead of
unsupported percentages.

Return ONLY valid JSON (no markdown) with this structure:
{{
  "processes": [
    {{"name": "process name", "description": "what it does", "manual_effort": "high/medium/low"}}
  ],
  "inefficiencies": [
    {{"issue": "problem", "impact": "impact", "frequency": "how often"}}
  ],
  "bottlenecks": [
    {{"location": "where", "cause": "why", "delay_time": "time"}}
  ],
  "automation_opportunities": [
    {{"task": "task", "automation_potential": "high/medium/low", "complexity": "easy/medium/hard"}}
  ],
  "decision_patterns": [
    {{"decision_type": "type", "current_method": "method", "rules": "rules"}}
  ]
}}"""

    return llm_provider.generate_json_object(prompt)
