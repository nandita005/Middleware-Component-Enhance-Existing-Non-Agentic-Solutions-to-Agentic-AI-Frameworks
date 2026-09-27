"""Stage 1 - Parsing agent.

Extracts high level metadata about the uploaded (non-agentic) system documents.
All LLM calls go through utils.llm_provider, never a provider SDK directly.
"""

from utils import llm_provider


def parse_documents(documents):
    combined_content = "\n\n---\n\n".join([
        f"File: {doc.get('name', 'document')}\n"
        f"Content: {str(doc.get('content', ''))[:3000]}"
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

    data = llm_provider.generate_json_object(prompt)

    return {
        "document_count": data.get("document_count", len(documents)),
        "document_types": data.get("document_types") or [],
        "total_processes": data.get("total_processes", 0),
        "key_entities": data.get("key_entities") or [],
        "primary_domain": data.get("primary_domain") or "Business Process",
        "summary": data.get("summary") or "",
        "documents_analyzed": [
            {
                "name": doc.get("name", "document"),
                "characters": len(str(doc.get("content", ""))),
            }
            for doc in documents
        ],
    }
