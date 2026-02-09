import google.generativeai as genai
import os
from dotenv import load_dotenv

load_dotenv()
genai.configure(api_key=os.getenv('GEMINI_API_KEY'))
model = genai.GenerativeModel('gemini-2.5-flash')

def parse_documents(documents):
    """Parse uploaded documents using Gemini AI"""
    
    combined_content = "\n\n---\n\n".join([
        f"File: {doc['name']}\nContent: {doc['content'][:3000]}"
        for doc in documents
    ])
    
    prompt = f"""Analyze these business documents and extract key information:

{combined_content}

Return ONLY valid JSON (no markdown, no code blocks) with this exact structure:
{{
  "document_count": {len(documents)},
  "document_types": ["type1", "type2"],
  "total_processes": 0,
  "key_entities": ["entity1", "entity2"],
  "primary_domain": "domain name",
  "summary": "brief summary"
}}"""
    
    try:
        response = model.generate_content(prompt)
        text = response.text.strip()
        
        # Clean markdown if present
        text = text.replace('```json', '').replace('```', '').strip()
        
        import json
        return json.loads(text)
    except Exception as e:
        print(f"Parsing error: {e}")
        return {
            "document_count": len(documents),
            "document_types": ["Unknown"],
            "total_processes": 0,
            "key_entities": [],
            "primary_domain": "Business Process",
            "summary": f"Parsed {len(documents)} documents"
        }