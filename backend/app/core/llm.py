import asyncio
import hashlib
import math
from functools import lru_cache
from langchain_groq import ChatGroq
from app.core.config import settings


def get_chat_model(temperature: float = 0.0) -> ChatGroq:
    """Return a configured ChatGroq client for AI-A, AI-B, and AI-C LangGraph nodes."""
    if not settings.GROQ_API_KEY:
        raise RuntimeError("GROQ_API_KEY is not set in environment variables.")
    return ChatGroq(
        model=settings.LLM_MODEL,
        api_key=settings.GROQ_API_KEY,
        temperature=temperature,
        max_retries=1,
        timeout=10.0,
    )


@lru_cache(maxsize=1)
def _load_sentence_transformer():
    try:
        from sentence_transformers import SentenceTransformer
        return SentenceTransformer(settings.EMBEDDING_MODEL)
    except Exception:
        return None


def _hash_fallback_embedding(text_input: str, dim: int) -> list[float]:
    """Deterministic unit-normalized fallback vector if local model weights are unavailable."""
    vec = [0.0] * dim
    tokens = [t.strip(".,:;()[]").lower() for t in text_input.split() if t.strip()]
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


async def embed_text(text_input: str) -> list[float]:
    """Generate 384-dim embeddings locally via SentenceTransformers (shared by seeding and RAG)."""
    model = _load_sentence_transformer()
    if model is not None:
        vec = await asyncio.to_thread(
            lambda: model.encode(text_input, normalize_embeddings=True).tolist()
        )
        return vec
    return _hash_fallback_embedding(text_input, settings.EMBEDDING_DIM)