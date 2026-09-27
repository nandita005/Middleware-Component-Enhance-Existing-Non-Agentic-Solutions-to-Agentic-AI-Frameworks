# utils/db_weaviate.py
"""
Weaviate Cloud helper functions:
- get_client()      -> return an authenticated client
- ensure_schema()   -> create ReportChunk class if missing
- index_chunk(...)  -> store one text + embedding vector
"""

import os
from datetime import datetime

import weaviate
from weaviate.auth import AuthApiKey

WEAVIATE_CLASS_NAME = "ReportChunk"


def get_client() -> weaviate.Client:
    """
    Create a Weaviate client using:
      WEAVIATE_URL
      WEAVIATE_API_KEY
    from the .env file.
    """
    url = os.getenv("WEAVIATE_URL")
    api_key = os.getenv("WEAVIATE_API_KEY")

    if not url or not api_key:
        raise RuntimeError("WEAVIATE_URL or WEAVIATE_API_KEY not set in environment")

    return weaviate.Client(
        url=url,
        auth_client_secret=AuthApiKey(api_key),
        additional_headers={},  # we provide our own embeddings
    )


def ensure_schema():
    """
    Ensure that the ReportChunk class exists.
    Uses 'none' vectorizer because we send our own vectors.
    """
    client = get_client()
    schema = client.schema.get()
    existing_classes = [c["class"] for c in schema.get("classes", [])]

    if WEAVIATE_CLASS_NAME not in existing_classes:
        client.schema.create_class(
            {
                "class": WEAVIATE_CLASS_NAME,
                "vectorizer": "none",
                "properties": [
                    {"name": "project_id", "dataType": ["string"]},
                    {"name": "section_name", "dataType": ["string"]},
                    {"name": "content", "dataType": ["text"]},
                    {"name": "created_at", "dataType": ["date"]},
                ],
            }
        )


def index_chunk(project_id: str, section_name: str, content: str, embedding: list[float]):
    """
    Store one document chunk in Weaviate with its embedding vector.
    """
    client = get_client()
    ensure_schema()

    data_obj = {
        "project_id": project_id,
        "section_name": section_name,
        "content": content,
        "created_at": datetime.utcnow().isoformat(),
    }

    client.data_object.create(
        data_obj,
        class_name=WEAVIATE_CLASS_NAME,
        vector=embedding,
    )
