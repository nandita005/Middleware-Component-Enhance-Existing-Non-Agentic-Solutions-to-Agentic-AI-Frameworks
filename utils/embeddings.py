# utils/embeddings.py
"""
Embedding helper using Gemini.
- get_embedding(text) -> returns a list[float] embedding for the text.
"""

import os
import google.generativeai as genai

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY not set in environment")

genai.configure(api_key=GEMINI_API_KEY)

EMBED_MODEL = "text-embedding-004"  # adjust if you use a different one


def get_embedding(text: str) -> list[float]:
    """
    Generate an embedding vector for the given text using Gemini.
    """
    # Gemini prefers single-line text for embeddings
    text = text.replace("\n", " ")

    resp = genai.embed_content(
        model=EMBED_MODEL,
        content=text,
    )

    # Depending on SDK version, resp may be dict-like or an object
    # Handle both possibilities
    embedding = getattr(resp, "embedding", None) or resp.get("embedding")
    if embedding is None:
        raise RuntimeError("Gemini embedding response did not contain 'embedding'")

    return embedding
