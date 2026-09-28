"""Weaviate vector store abstraction.

Design rules:
  * connection settings come from ``WEAVIATE_URL`` / ``WEAVIATE_API_KEY``
  * no credential is ever hard-coded or echoed back to callers
  * every failure degrades into a structured status object instead of raising
    into the pipeline

All collection reads and writes are performed with the currently installed
stable ``weaviate-client`` v4 API (``weaviate.classes``).
"""

from __future__ import annotations

import os
import threading
import uuid
from collections.abc import Sequence
from contextlib import suppress
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from utils.embeddings import embed_text

COLLECTION_NAME = "WorkflowChunk"

_CLIENT_LOCK = threading.Lock()
_CLIENT: Any = None
_STATUS: dict[str, Any] = {
    "configured": False,
    "connected": False,
    "collection": COLLECTION_NAME,
    "chunk_count": 0,
    "error": "",
    "mode": "unavailable",
}


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

def _raw_url() -> str:
    return (os.getenv("WEAVIATE_URL") or "").strip()


def _raw_key() -> str:
    return (os.getenv("WEAVIATE_API_KEY") or "").strip()


def is_configured() -> bool:
    """True when a Weaviate endpoint has been supplied through the environment."""
    return bool(_raw_url())


def _endpoint_parts() -> dict[str, Any]:
    url = _raw_url()
    parsed = urlparse(url if "://" in url else f"http://{url}")
    secure = parsed.scheme == "https"
    host = parsed.hostname or "localhost"
    if parsed.port:
        port = parsed.port
    else:
        port = 443 if secure else 8080
    grpc_port = 443 if secure else 50051
    return {
        "http_host": host,
        "http_port": port,
        "http_secure": secure,
        "grpc_host": host,
        "grpc_port": grpc_port,
        "grpc_secure": secure,
    }


def _mark(**updates: Any) -> dict[str, Any]:
    _STATUS.update(updates)
    _STATUS["configured"] = is_configured()
    _STATUS["mode"] = (
        "connected" if _STATUS.get("connected") else "degraded"
    ) if _STATUS["configured"] else "unavailable"
    return dict(_STATUS)


def _reset_status() -> None:
    """Test hook: forget any cached connection/status state."""
    global _CLIENT
    with _CLIENT_LOCK:
        if _CLIENT is not None:
            with suppress(Exception):  # pragma: no cover - best effort close
                _CLIENT.close()
        _CLIENT = None
    _STATUS.update(
        configured=is_configured(), connected=False, chunk_count=0, error=""
    )
    _STATUS["mode"] = "connected" if _STATUS["configured"] else "unavailable"


# ---------------------------------------------------------------------------
# Connection lifecycle
# ---------------------------------------------------------------------------

def _build_client():
    import weaviate

    parts = _endpoint_parts()
    key = _raw_key()
    kwargs: dict[str, Any] = {
        "http_host": parts["http_host"],
        "http_port": parts["http_port"],
        "http_secure": parts["http_secure"],
        "grpc_host": parts["grpc_host"],
        "grpc_port": parts["grpc_port"],
        "grpc_secure": parts["grpc_secure"],
        "skip_init_checks": True,
    }
    if key:
        kwargs["auth_credentials"] = weaviate.auth.AuthApiKey(key)
    return weaviate.connect_to_custom(**kwargs)


def get_client():
    """Return a live client, or ``None`` with a populated status on failure."""
    global _CLIENT

    if not is_configured():
        _mark(
            connected=False,
            error="WEAVIATE_URL is not configured; vector retrieval is disabled.",
        )
        return None

    with _CLIENT_LOCK:
        if _CLIENT is not None:
            alive = False
            with suppress(Exception):
                alive = bool(_CLIENT.is_connected())
            if alive:
                _mark(connected=True, error="")
                return _CLIENT
            with suppress(Exception):
                _CLIENT.close()
            _CLIENT = None
            _mark(connected=False, error="Weaviate connection dropped.")

        try:
            client = _build_client()
            ready = bool(client.is_ready())
            _CLIENT = client
            _mark(
                connected=ready,
                error="" if ready else "Weaviate endpoint is not ready yet.",
            )
            return client if ready else None
        except Exception as exc:  # noqa: BLE001 - degrade, never crash
            _CLIENT = None
            _mark(connected=False, error=f"Weaviate connection failed: {exc}")
            return None


# ---------------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------------

def ensure_collection() -> bool:
    """Create the workflow chunk collection when it does not exist yet."""
    from weaviate.classes.config import Configure, DataType, Property

    client = get_client()
    if client is None:
        return False

    try:
        if client.collections.exists(COLLECTION_NAME):
            return True
        client.collections.create(
            COLLECTION_NAME,
            description="Workflow document chunks for RAG retrieval",
            vectorizer=Configure.Vectorizer.none(),
            properties=[
                Property(name="text", data_type=DataType.TEXT),
                Property(name="project_id", data_type=DataType.TEXT),
                Property(name="document_id", data_type=DataType.TEXT),
                Property(name="document_name", data_type=DataType.TEXT),
                Property(name="source", data_type=DataType.TEXT),
                Property(name="workflow_domain", data_type=DataType.TEXT),
                Property(name="stage", data_type=DataType.TEXT),
                Property(name="chunk_index", data_type=DataType.INT),
                Property(name="created_at", data_type=DataType.TEXT),
            ],
        )
        _mark(error="")
        return True
    except Exception as exc:  # noqa: BLE001
        _mark(error=f"Weaviate schema error: {exc}")
        return False


def get_status(force_probe: bool = False) -> dict[str, Any]:
    """Return the current vector-store status without raising."""
    if force_probe or (_STATUS["configured"] and not _STATUS["connected"]):
        client = get_client()
        if client is not None:
            ensure_collection()
    status = dict(_STATUS)
    status["configured"] = is_configured()
    status["collection"] = COLLECTION_NAME
    return status


# ---------------------------------------------------------------------------
# Writes
# ---------------------------------------------------------------------------

def store_chunks(
    chunks: Sequence[dict[str, Any]],
    project_id: str,
    *,
    source: str = "upload",
    stage: str = "ingestion",
) -> list[str]:
    """Persist chunk dicts (``text`` required) and return stored UUIDs.

    Returns an empty list when the store is unavailable so the caller can
    report a degraded RAG state instead of failing the upload.
    """
    if not chunks:
        return []

    if not ensure_collection():
        return []

    client = get_client()
    if client is None:
        return []

    try:
        collection = client.collections.get(COLLECTION_NAME)
    except Exception as exc:  # noqa: BLE001
        _mark(error=f"Weaviate collection error: {exc}")
        return []

    stored: list[str] = []
    for index, chunk in enumerate(chunks):
        text = str(chunk.get("text") or "").strip()
        if not text:
            continue
        chunk_id = str(uuid.uuid4())
        try:
            collection.data.insert(
                properties={
                    "text": text,
                    "project_id": project_id,
                    "document_id": str(chunk.get("document_id") or ""),
                    "document_name": str(chunk.get("document_name") or ""),
                    "source": source,
                    "workflow_domain": str(chunk.get("workflow_domain") or ""),
                    "stage": stage,
                    "chunk_index": int(chunk.get("chunk_index", index)),
                    "created_at": datetime.now(timezone.utc).isoformat(),
                },
                vector=embed_text(text),
                uuid=chunk_id,
            )
            stored.append(chunk_id)
        except Exception as exc:  # noqa: BLE001
            _mark(error=f"Weaviate write failed: {exc}")
            return stored

    _STATUS["chunk_count"] = _STATUS.get("chunk_count", 0) + len(stored)
    _mark(error="")
    return stored


def delete_project(project_id: str) -> int:
    """Drop every chunk belonging to a project. Returns rows removed."""
    client = get_client()
    if client is None:
        return 0
    try:
        from weaviate.classes.query import Filter

        collection = client.collections.get(COLLECTION_NAME)
        result = collection.data.delete_many(
            where=Filter.by_property("project_id").equal(project_id)
        )
        return int(getattr(result, "successful", 0) or 0)
    except Exception as exc:  # noqa: BLE001
        _mark(error=f"Weaviate delete failed: {exc}")
        return 0


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------

def search(
    query: str,
    *,
    top_k: int = 4,
    project_id: str | None = None,
    min_similarity: float = 0.05,
) -> list[dict[str, Any]]:
    """Semantic retrieval over stored workflow chunks.

    Always returns a list; connection or schema failures produce an empty list
    with the reason recorded in :func:`get_status`.
    """
    if not query or not query.strip():
        return []

    client = get_client()
    if client is None:
        return []

    try:
        from weaviate.classes.query import Filter, MetadataQuery

        collection = client.collections.get(COLLECTION_NAME)
        vector = embed_text(query)
        kwargs: dict[str, Any] = {
            "limit": max(1, int(top_k)),
            "return_metadata": MetadataQuery(distance=True),
        }
        if project_id:
            kwargs["filters"] = Filter.by_property("project_id").equal(project_id)

        response = collection.query.near_vector(near_vector=vector, **kwargs)
    except Exception as exc:  # noqa: BLE001
        _mark(error=f"Weaviate query failed: {exc}")
        return []

    results: list[dict[str, Any]] = []
    for obj in getattr(response, "objects", []) or []:
        props = getattr(obj, "properties", {}) or {}
        metadata = getattr(obj, "metadata", None)
        distance = float(getattr(metadata, "distance", 1.0) or 1.0)
        similarity = max(0.0, 1.0 - distance)
        if similarity < min_similarity:
            continue
        results.append(
            {
                "id": str(getattr(obj, "uuid", "")),
                "text": props.get("text", ""),
                "project_id": props.get("project_id", ""),
                "document_name": props.get("document_name", ""),
                "workflow_domain": props.get("workflow_domain", ""),
                "source": props.get("source", ""),
                "stage": props.get("stage", ""),
                "similarity": round(similarity, 4),
                "label": "retrieved",
            }
        )

    _mark(error="")
    results.sort(key=lambda item: item["similarity"], reverse=True)
    return results[:top_k]
