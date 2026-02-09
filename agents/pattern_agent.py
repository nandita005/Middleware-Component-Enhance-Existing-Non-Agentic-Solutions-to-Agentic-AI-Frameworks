import google.generativeai as genai
import os
import json
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
model = genai.GenerativeModel('gemini-2.5-flash')

def recognize_patterns(analysis):
    """Recognize workflow patterns using Gemini AI"""
    
    prompt = f"""Based on this workflow analysis:
{json.dumps(analysis, indent=2)}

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
  "impact_metrics": {{
    "time_waste_hours_per_month": 100,
    "error_rate_percentage": 15,
    "cost_per_month": 5000,
    "affected_employees": 10
  }}
}}"""
    
    try:
        response = model.generate_content(prompt)
        text = response.text.strip().replace('```json', '').replace('```', '').strip()
        return json.loads(text)
    except Exception as e:
        print(f"Pattern recognition error: {e}")
        return {
            "patterns": [],
            "severity_scores": {"high_priority": [], "medium_priority": [], "low_priority": []},
            "impact_metrics": {
                "time_waste_hours_per_month": 0,
                "error_rate_percentage": 0,
                "cost_per_month": 0,
                "affected_employees": 0
            }
        }