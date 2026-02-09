import google.generativeai as genai
import os
import json
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
model = genai.GenerativeModel('gemini-2.5-flash')

def generate_roadmap(framework, simulation):
    """Generate implementation roadmap using Gemini AI"""
    
    prompt = f"""Create an implementation roadmap for this AI agent system:

Framework: {json.dumps(framework, indent=2)}
Simulation: {json.dumps(simulation, indent=2)}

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
  "roi": {{
    "initial_investment": "120",
    "annual_savings": "450",
    "breakeven_months": "3.2",
    "three_year_roi": "875"
  }},
  "timeline": "16 weeks",
  "success_criteria": ["criteria1", "criteria2"]
}}"""
    
    try:
        response = model.generate_content(prompt)
        text = response.text.strip().replace('```json', '').replace('```', '').strip()
        return json.loads(text)
    except Exception as e:
        print(f"Roadmap generation error: {e}")
        return {
            "phases": [],
            "risks": [],
            "roi": {
                "initial_investment": "0",
                "annual_savings": "0",
                "breakeven_months": "0",
                "three_year_roi": "0"
            },
            "timeline": "Unknown",
            "success_criteria": []
        }