"""Local, deterministic embedding helpers used by the RAG retrieval layer.

The middleware must be able to demonstrate retrieval without any paid
embedding service, so embeddings are produced with a stable feature-hashing
scheme (word + character-trigram hashing into a fixed-width signed vector,
followed by L2 normalisation). The interface is deliberately small so a remote
embedding backend can be dropped in later without touching callers.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Iterable, Sequence

EMBEDDING_DIMENSIONS = 256

_TOKEN_RE = re.compile(r"[a-z0-9]+")

STOPWORDS = frozenset(
    ["a", "an", "the", "and", "or", "but", "if", "then", "else", "for", "to", "of", "in", "on", "at", "by", "with", "from", "as", "is", "are", "was", "were", "be", "been", "being", "it", "its", "this", "that", "these", "those", "we", "you", "they", "he", "she", "i", "not", "no", "yes", "do", "does", "did", "done", "have", "has", "had", "will", "would", "can", "could", "should", "may", "might", "must", "about", "into", "over", "under", "up", "down", "out", "off", "again", "more", "most", "other", "some", "such", "only", "own", "same", "so", "than", "too", "very"]
)


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens with stopwords removed."""
    if not text:
        return []
    return [t for t in _TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


def _features(text: str) -> Iterable[str]:
    """Yield hashed features: single tokens plus overlapping character 3-grams.

    Character trigrams keep short/overlapping business vocabulary similar even
    when the exact tokenisation differs between documents.
    """
    tokens = tokenize(text)
    for token in tokens:
        yield token
        if len(token) > 3:
            for index in range(len(token) - 2):
                yield token[index:index + 3]


def _hash_feature(feature: str) -> tuple[int, int]:
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    value = int.from_bytes(digest, "big")
    bucket = value % EMBEDDING_DIMENSIONS
    sign = 1.0 if (value >> 61) & 1 else -1.0
    return bucket, sign


def embed_text(text: str, dimensions: int = EMBEDDING_DIMENSIONS) -> list[float]:
    """Return a normalised embedding for ``text``."""
    if dimensions != EMBEDDING_DIMENSIONS:
        raise ValueError("embed_text uses the module default dimension only")

    vector = [0.0] * EMBEDDING_DIMENSIONS
    for feature in _features(text or ""):
        bucket, sign = _hash_feature(feature)
        vector[bucket] += sign

    norm = math.sqrt(sum(value * value for value in vector))
    if norm == 0.0:
        return vector
    return [value / norm for value in vector]


def embed_batch(texts: Sequence[str]) -> list[list[float]]:
    """Embed a sequence of texts in order."""
    return [embed_text(text) for text in texts]


def cosine_similarity(left: Sequence[float], right: Sequence[float]) -> float:
    """Cosine similarity between two equally sized vectors."""
    if not left or not right or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = math.sqrt(sum(a * a for a in left))
    right_norm = math.sqrt(sum(b * b for b in right))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return dot / (left_norm * right_norm)
