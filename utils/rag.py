"""RAG orchestration: chunking, ingestion and retrieval-context assembly.

``retrieve_context`` is the single entry point the agents use. It never raises;
when Weaviate is unavailable it returns a structured degraded-mode result so the
pipeline keeps working with an explicit, honest message.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from typing import Any

from utils import vector_store

CHUNK_SIZE = 900
CHUNK_OVERLAP = 150
DEFAULT_TOP_K = 4

DEGRADED_NOT_CONFIGURED = (
    "Vector retrieval unavailable: WEAVIATE_URL is not configured. "
    "Agents continue without retrieved context."
)
DEGRADED_DISCONNECTED = (
    "Vector retrieval degraded: the Weaviate endpoint could not be reached. "
    "Agents continue without retrieved context."
)


def chunk_text(
    text: str,
    *,
    size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """Split text into overlapping windows, preferring paragraph boundaries."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    size = max(200, int(size))
    overlap = max(0, min(int(overlap), size // 2))

    paragraphs = [p.strip() for p in cleaned.split("\n") if p.strip()]
    chunks: list[str] = []
    buffer = ""

    def flush() -> None:
        nonlocal buffer
        if buffer.strip():
            chunks.append(buffer.strip())
        buffer = ""

    for paragraph in paragraphs:
        while len(paragraph) > size:
            window, paragraph = paragraph[:size], paragraph[size - overlap:]
            flush()
            chunks.append(window.strip())
        if len(buffer) + len(paragraph) + 1 <= size:
            buffer = f"{buffer}\n{paragraph}".strip()
        else:
            flush()
            buffer = paragraph
    flush()

    if len(chunks) > 1 and overlap and chunks[-1] == chunks[-2]:
        chunks.pop()
    return chunks


def build_chunks(
    documents: Sequence[dict[str, Any]],
    project_id: str,
    *,
    domain: str = "",
    stage: str = "ingestion",
) -> list[dict[str, Any]]:
    """Turn parsed documents into ingestable chunk records."""
    records: list[dict[str, Any]] = []
    for document in documents or []:
        name = str(document.get("name") or "document")
        document_id = str(document.get("id") or uuid.uuid4())
        text = str(document.get("content") or "")
        for index, piece in enumerate(chunk_text(text)):
            records.append(
                {
                    "text": piece,
                    "document_id": document_id,
                    "document_name": name,
                    "workflow_domain": domain,
                    "chunk_index": index,
                    "stage": stage,
                }
            )
    return records


def ingest_documents(
    documents: Sequence[dict[str, Any]],
    project_id: str,
    *,
    domain: str = "",
    stage: str = "ingestion",
) -> dict[str, Any]:
    """Store document chunks in Weaviate; never raises."""
    if not vector_store.is_configured():
        return {
            "status": "unavailable",
            "degraded": True,
            "stored_chunks": 0,
            "message": DEGRADED_NOT_CONFIGURED,
        }

    records = build_chunks(documents, project_id, domain=domain, stage=stage)
    if not records:
        return {
            "status": "empty",
            "degraded": False,
            "stored_chunks": 0,
            "message": "No text available to index.",
        }

    stored = vector_store.store_chunks(
        records, project_id, source="upload", stage=stage
    )
    status = vector_store.get_status()
    if not status.get("connected"):
        return {
            "status": "degraded",
            "degraded": True,
            "stored_chunks": len(stored),
            "message": status.get("error") or DEGRADED_DISCONNECTED,
        }
    return {
        "status": "ready",
        "degraded": False,
        "stored_chunks": len(stored),
        "message": f"Indexed {len(stored)} chunk(s) into Weaviate.",
    }


def retrieve_context(
    query: str,
    *,
    top_k: int = DEFAULT_TOP_K,
    project_id: str | None = None,
    purpose: str = "pipeline",
) -> dict[str, Any]:
    """Return retrieved context for an agent prompt.

    Shape (always present keys):
        status, degraded, message, chunks, context_text, query, purpose
    """
    query = (query or "").strip()
    base: dict[str, Any] = {
        "status": "unavailable",
        "degraded": True,
        "message": DEGRADED_NOT_CONFIGURED,
        "chunks": [],
        "context_text": "",
        "query": query,
        "purpose": purpose,
        "label": "retrieved",
    }

    if not query:
        base["status"] = "empty"
        base["message"] = "No retrieval query supplied."
        return base

    if not vector_store.is_configured():
        return base

    status = vector_store.get_status(force_probe=True)
    if not status.get("connected"):
        base["status"] = "degraded"
        base["message"] = status.get("error") or DEGRADED_DISCONNECTED
        return base

    chunks = vector_store.search(query, top_k=top_k, project_id=project_id)
    if not chunks:
        base["status"] = "empty"
        base["degraded"] = False
        base["message"] = (
            "Weaviate reachable but no matching workflow chunks were found."
        )
        return base

    lines = [
        f"[{index}] ({chunk['similarity']:.2f}) "
        f"{chunk['document_name']}: {chunk['text']}"
        for index, chunk in enumerate(chunks, start=1)
    ]
    base.update(
        status="ready",
        degraded=False,
        message=f"Retrieved {len(chunks)} chunk(s) from Weaviate.",
        chunks=chunks,
        context_text="\n".join(lines),
    )
    return base


def context_block(result) -> str:
    """Render retrieved context as a prompt fragment (empty when degraded).

    Accepts either a retrieval result mapping or a pre-rendered context string.
    """
    if isinstance(result, str):
        text = result
    else:
        text = (result or {}).get("context_text") or ""
    if not text:
        return ""
    return (
        "RETRIEVED WORKFLOW CONTEXT (semantic retrieval, top matches):\n"
        f"{text}\n"
        "End of retrieved context. Ground claims in this context where it is "
        "relevant and keep it separate from the source documents.\n"
    )
