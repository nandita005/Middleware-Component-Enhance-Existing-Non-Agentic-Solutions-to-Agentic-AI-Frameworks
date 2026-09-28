"""Weaviate abstraction: configuration, degraded mode, chunking, embeddings."""

from utils import rag, vector_store
from utils.embeddings import cosine_similarity, embed_batch, embed_text


def test_unconfigured_store_is_degraded_not_broken(monkeypatch):
    monkeypatch.delenv("WEAVIATE_URL", raising=False)

    assert vector_store.is_configured() is False
    status = vector_store.get_status()
    assert status["configured"] is False
    assert status["connected"] is False
    assert status["mode"] == "unavailable"
    assert status["collection"] == "WorkflowChunk"

    vector_store._reset_status()
    assert vector_store.store_chunks([{"text": "hello"}], "p1") == []
    assert vector_store.search("hello") == []
    assert vector_store.get_client() is None


def test_status_never_contains_credentials(monkeypatch):
    monkeypatch.setenv("WEAVIATE_URL", "https://abc.weaviate.network")
    monkeypatch.setenv("WEAVIATE_API_KEY", "super-secret-weaviate-key")
    vector_store._reset_status()

    def unreachable():
        raise RuntimeError("no network during tests")

    monkeypatch.setattr(vector_store, "_build_client", unreachable)
    try:
        status = vector_store.get_status(force_probe=True)
        assert status["configured"] is True
        assert status["connected"] is False
        assert "super-secret-weaviate-key" not in str(status)
        assert "super-secret-weaviate-key" not in status.get("error", "")
    finally:
        monkeypatch.delenv("WEAVIATE_URL")
        monkeypatch.delenv("WEAVIATE_API_KEY")
        vector_store._reset_status()


def test_endpoint_parts_parse_url(monkeypatch):
    monkeypatch.setenv("WEAVIATE_URL", "https://example.weaviate.cloud")
    parts = vector_store._endpoint_parts()
    assert parts["http_host"] == "example.weaviate.cloud"
    assert parts["http_port"] == 443
    assert parts["http_secure"] is True
    assert parts["grpc_secure"] is True


def test_chunk_text_splits_and_overlaps():
    text = "\n\n".join(f"Step {index} of the order workflow." for index in range(40))
    chunks = rag.chunk_text(text, size=200, overlap=40)

    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)
    assert all(chunk.strip() for chunk in chunks)
    assert rag.chunk_text("") == []


def test_ingest_reports_degraded_mode_when_unavailable(monkeypatch):
    monkeypatch.delenv("WEAVIATE_URL", raising=False)
    vector_store._reset_status()

    result = rag.ingest_documents(
        [{"name": "a.txt", "content": "orders are re-keyed"}], "p1"
    )

    assert result["degraded"] is True
    assert result["stored_chunks"] == 0
    assert "WEAVIATE_URL" in result["message"]


def test_retrieve_context_returns_structured_degraded_result(monkeypatch):
    monkeypatch.delenv("WEAVIATE_URL", raising=False)
    vector_store._reset_status()

    result = rag.retrieve_context("order intake", purpose="knowledge_analysis")

    assert result["status"] == "unavailable"
    assert result["degraded"] is True
    assert result["context_text"] == ""
    assert result["query"] == "order intake"
    assert rag.context_block(result) == ""


def test_store_and_search_roundtrip_with_fake_client(monkeypatch):
    class _Collection:
        def __init__(self):
            self.inserted = []

        @property
        def data(self):
            return self

        def insert(self, **kwargs):
            self.inserted.append(kwargs)

        def delete_many(self, **kwargs):
            return None

        @property
        def query(self):
            return self

        def near_vector(self, near_vector, limit=4, **kwargs):
            class _Obj:
                pass

            obj = _Obj()
            obj.uuid = "chunk-1"
            obj.properties = {
                "text": "orders are re-keyed into the ERP",
                "project_id": "p1",
                "document_name": "sop.txt",
                "workflow_domain": "Order to Cash",
                "source": "upload",
                "stage": "ingestion",
                "chunk_index": 0,
            }
            obj.metadata = type("M", (), {"distance": 0.25})()

            class _Response:
                def __init__(self, objects):
                    self.objects = objects

            return _Response([obj])

    class _Collections:
        def __init__(self, collection):
            self._collection = collection

        def exists(self, name):
            return True

        def create(self, *args, **kwargs):
            return None

        def get(self, name):
            return self._collection

    class _Client:
        def __init__(self, collection):
            self.collections = _Collections(collection)

        def is_connected(self):
            return True

        def is_ready(self):
            return True

        def close(self):
            return None

    collection = _Collection()
    monkeypatch.setenv("WEAVIATE_URL", "http://localhost:8080")
    monkeypatch.setattr(vector_store, "_build_client", lambda: _Client(collection))
    monkeypatch.setattr(vector_store, "ensure_collection", lambda: True)
    vector_store._reset_status()

    try:
        stored = vector_store.store_chunks(
            [{"text": "orders are re-keyed into the ERP", "document_name": "sop.txt"}],
            "p1",
        )
        assert len(stored) == 1
        assert collection.inserted[0]["vector"] == embed_text(
            "orders are re-keyed into the ERP"
        )
        assert collection.inserted[0]["properties"]["project_id"] == "p1"

        hits = vector_store.search("orders re-keyed", project_id="p1")
        assert hits and hits[0]["similarity"] > 0.5
        assert hits[0]["document_name"] == "sop.txt"

        status = vector_store.get_status()
        assert status["connected"] is True
        assert status["mode"] == "connected"
        assert status["chunk_count"] == 1
    finally:
        monkeypatch.delenv("WEAVIATE_URL")
        vector_store._reset_status()


# ---------------------------------------------------------------------------
# Embeddings
# ---------------------------------------------------------------------------

def test_embeddings_are_deterministic_and_normalised():
    first = embed_text("manual order intake workflow")
    second = embed_text("manual order intake workflow")

    assert first == second
    assert len(first) == 256
    norm = sum(value * value for value in first) ** 0.5
    assert abs(norm - 1.0) < 1e-6
    assert embed_text("") == [0.0] * 256


def test_embeddings_rank_related_text_higher():
    query = embed_text("manual order approval workflow")
    related = embed_text("orders are approved manually after credit review")
    unrelated = embed_text("catering menu for the annual picnic")

    assert cosine_similarity(query, related) > cosine_similarity(query, unrelated)


def test_embed_batch_preserves_order():
    vectors = embed_batch(["alpha", "beta"])
    assert len(vectors) == 2
    assert vectors[0] == embed_text("alpha")
