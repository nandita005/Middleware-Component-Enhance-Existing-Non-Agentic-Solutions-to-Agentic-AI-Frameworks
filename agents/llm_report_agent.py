import os
import google.generativeai as genai

genai.configure(api_key=os.getenv("GEMINI_API_KEY"))

def generate_llm_report(report_type: str, payload: dict) -> str:
    """
    Return fully formatted HTML for UI sections.
    """

    prompt = f"""
    You are an Agentic AI Transformation Analyst.
    Generate a detailed HTML report.

    SECTION TYPE: {report_type}
    PIPELINE DATA:
    {payload}

    IMPORTANT RULES:
    - Return *clean HTML only*
    - No markdown, no backticks
    - Must contain headings, bullet points, tables, or charts (text-based)
    - Keep the structure readable
    """

    model = genai.GenerativeModel("gemini-2.5-flash")
    result = model.generate_content(prompt)

    return result.text.strip()
