import google.generativeai as genai
import os
import json
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
model = genai.GenerativeModel('gemini-2.5-flash')

def map_to_framework(patterns, analysis):
    """Map workflow to agentic framework using Gemini AI"""
    
    prompt = f"""Design an AI agent system for this workflow:

Patterns: {json.dumps(patterns, indent=2)}
Analysis: {json.dumps(analysis, indent=2)}

Return ONLY valid JSON (no markdown):
{{
  "agents": [
    {{
      "name": "Agent Name",
      "role": "Primary Role",
      "icon": "emoji",
      "description": "what it does",
      "responsibilities": ["task1", "task2"],
      "skills": ["skill1", "skill2"],
      "fit_score": 95,
      "goal": "primary objective",
      "triggers": ["when to activate"]
    }}
  ],
  "collaboration_model": {{
    "workflow": "step-by-step agent interaction",
    "communication_pattern": "how agents coordinate",
    "handoff_points": ["point1", "point2"]
  }},
  "automation_coverage": {{
    "percentage": 85,
    "automated_tasks": ["task1", "task2"],
    "human_tasks": ["task1", "task2"]
  }},
  "metrics": {{
    "expected_time_reduction": "70%",
    "expected_cost_reduction": "60%",
    "expected_accuracy_improvement": "90%"
  }},
  "human_oversight": ["oversight1", "oversight2"]
}}"""
    
    try:
        response = model.generate_content(prompt)
        text = response.text.strip().replace('```json', '').replace('```', '').strip()
        return json.loads(text)
    except Exception as e:
        print(f"Framework mapping error: {e}")
        return {
            "agents": [],
            "collaboration_model": {},
            "automation_coverage": {"percentage": 0, "automated_tasks": [], "human_tasks": []},
            "metrics": {},
            "human_oversight": []
        }