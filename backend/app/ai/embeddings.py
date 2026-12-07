"""Embeddings: a deterministic mock and an env-driven real provider.

The **same** embedder is used for ingest and query (required for meaningful cosine scores).
``MockEmbedder`` is deterministic and offline: it projects text onto a small set of orthogonal
*topic* blocks (approval, payment, delivery, …) plus a light per-token component. Two texts about
the same topic land close in cosine space; unrelated text lands far — enough for the demo's
retrieval to behave like a real embedder, with no model or network. The real path (`HttpEmbedder`)
calls an OpenAI-compatible embeddings endpoint and is not exercised by the offline suite.
"""

import math
import re
from abc import ABC, abstractmethod
from functools import lru_cache

from app.core.config import settings

# Topic → trigger keywords. Each topic owns a distinct, orthogonal block of dimensions.
_TOPICS: dict[str, tuple[str, ...]] = {
    "approval": ("approve", "approval", "approver", "authoris", "sign-off", "cfo",
                 "department head", "finance controller", "matrix", "lakh", "threshold"),
    "payment": ("payment", "terms", "net 30", "net 45", "due", "trade terms"),
    "delivery": ("delivery", "goods receipt", "grn", "backorder", "shipment", "dispatch"),
    "returns": ("return", "replacement", "warranty", "defective", "rma"),
    "invoicing": ("invoice", "three-way", "three way", "tolerance", "variance", "hold", "match"),
    "credit": ("credit", "letter of credit", "exposure", "credit limit"),
    "datasheet": ("laptop", "vl-14", "ram", "ssd", "specification", "setup"),
}
_TOPIC_NAMES = list(_TOPICS)
_BLOCK = 16  # dims per topic block
_TOKEN_REGION_START = len(_TOPIC_NAMES) * _BLOCK + 8


class Embedder(ABC):
    @abstractmethod
    def embed(self, text: str) -> list[float]:
        ...

    def embed_many(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]


class MockEmbedder(Embedder):
    def __init__(self, dim: int | None = None) -> None:
        self.dim = dim or settings.embedding_storage_dim

    def embed(self, text: str) -> list[float]:
        low = text.lower()
        vec = [0.0] * self.dim

        for i, topic in enumerate(_TOPIC_NAMES):
            score = sum(low.count(kw) for kw in _TOPICS[topic])
            if score:
                base = i * _BLOCK
                for d in range(base, base + _BLOCK):
                    vec[d] += float(score)

        # Light per-token component for tie-breaking (kept out of the topic region).
        span = self.dim - _TOKEN_REGION_START
        for tok in re.findall(r"[a-z0-9]{3,}", low):
            d = _TOKEN_REGION_START + (hash(tok) % span)
            vec[d] += 0.15

        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0.0:
            return [1.0 / math.sqrt(self.dim)] * self.dim  # avoid a zero vector
        return [v / norm for v in vec]


class HttpEmbedder(Embedder):
    """Minimal OpenAI-compatible embeddings client (stdlib). Not used offline."""

    def embed(self, text: str) -> list[float]:
        import json
        import urllib.request

        base = settings.llm_base_url.rstrip("/")
        if not base or not settings.llm_api_key:
            raise RuntimeError("embedding provider is not configured")
        body = json.dumps({"model": settings.embedding_model, "input": text}).encode()
        req = urllib.request.Request(
            f"{base}/embeddings", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": f"Bearer {settings.llm_api_key}"},
        )
        with urllib.request.urlopen(req, timeout=settings.llm_timeout_seconds) as resp:
            vector = json.loads(resp.read())["data"][0]["embedding"]
        return _to_storage_vector(vector)


def _to_storage_vector(vector: list[float]) -> list[float]:
    """Pad model vectors to the existing pgvector column width without changing cosine scores."""
    if len(vector) != settings.embedding_dim:
        raise ValueError(
            f"Embedding model returned {len(vector)} dimensions; "
            f"EMBEDDING_DIM is configured as {settings.embedding_dim}"
        )
    if settings.embedding_dim > settings.embedding_storage_dim:
        raise ValueError("EMBEDDING_DIM cannot exceed the database vector column width")
    return [float(value) for value in vector] + [0.0] * (
        settings.embedding_storage_dim - settings.embedding_dim
    )


class SentenceTransformerEmbedder(Embedder):
    """Local sentence-transformers embeddings, padded to the existing pgvector width."""

    def __init__(self) -> None:
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "Local embeddings require the 'local-embeddings' extra. "
                "Install it with `python -m uv sync --extra local-embeddings`."
            ) from exc
        self.model = SentenceTransformer(settings.embedding_model)

    def embed(self, text: str) -> list[float]:
        vector = list(self.model.encode(text, normalize_embeddings=True))
        return _to_storage_vector(vector)


@lru_cache
def get_embedder() -> Embedder:
    if settings.embedding_provider == "mock":
        return MockEmbedder()
    if settings.embedding_provider == "local":
        return SentenceTransformerEmbedder()
    if settings.embedding_provider == "openai":
        return HttpEmbedder()
    raise ValueError(f"Unsupported embedding provider: {settings.embedding_provider}")
