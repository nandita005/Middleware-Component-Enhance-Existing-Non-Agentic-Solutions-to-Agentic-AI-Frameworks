import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
model = genai.GenerativeModel('gemini-2.5-flash')

def analyze_content(documents):
    """Analyze document content using Gemini AI"""
    
    combined_content = "\n\n---\n\n".join([
        f"File: {doc['name']}\nContent: {doc['content'][:3000]}"
        for doc in documents
    ])
    
    prompt = f"""You are an expert business process analyst. Analyze these documents:

{combined_content}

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
    {{"task": "task", "automation_potential": "percentage", "complexity": "easy/medium/hard"}}
  ],
  "decision_patterns": [
    {{"decision_type": "type", "current_method": "method", "rules": "rules"}}
  ]
}}"""
    
    try:
        response = model.generate_content(prompt)
        text = response.text.strip().replace('```json', '').replace('```', '').strip()
        
        import json
        return json.loads(text)
    except Exception as e:
        print(f"Analysis error: {e}")
        return {
            "processes": [],
            "inefficiencies": [],
            "bottlenecks": [],
            "automation_opportunities": [],
            "decision_patterns": []
        }