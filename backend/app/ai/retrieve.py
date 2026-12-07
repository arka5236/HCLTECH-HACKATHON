"""Filter-first retrieval over ``document_chunk``.

Filters run **before** the vector search, in SQL, so another company's or an out-of-date or
staff-only chunk is never even a candidate (the demo line: "the company filter runs before vector
search"). Only then does cosine similarity rank what remains. ``score = 1 - cosine_distance``;
the top score sets the confidence band (HIGH ≥ 0.80, MEDIUM ≥ 0.65, else LOW → not-found, no LLM).
"""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.ai.embeddings import Embedder
from app.ai.models import DocumentChunk, KnowledgeDocument
from app.core.enums import DocumentStatus

HIGH_THRESHOLD = 0.80
MEDIUM_THRESHOLD = 0.65
TOP_K = 4


@dataclass(frozen=True)
class Hit:
    document: str
    section: str | None
    version: str
    text: str
    score: float


@dataclass(frozen=True)
class Retrieval:
    hits: list[Hit]
    confidence: str  # HIGH / MEDIUM / LOW

    @property
    def confident(self) -> bool:
        return self.confidence in ("HIGH", "MEDIUM")


def _confidence(top_score: float) -> str:
    if top_score >= HIGH_THRESHOLD:
        return "HIGH"
    if top_score >= MEDIUM_THRESHOLD:
        return "MEDIUM"
    return "LOW"


def retrieve(
    db: Session,
    embedder: Embedder,
    org_id: int,
    question: str,
    today: date,
    top_k: int = TOP_K,
) -> Retrieval:
    """Return the top-k visible chunks for ``question`` with an overall confidence band."""
    qvec = embedder.embed(question)
    distance = DocumentChunk.embedding.cosine_distance(qvec).label("distance")

    stmt = (
        select(DocumentChunk, KnowledgeDocument, distance)
        .join(KnowledgeDocument, DocumentChunk.document_id == KnowledgeDocument.id)
        .where(
            # Company isolation: own org or global only.
            or_(
                KnowledgeDocument.organization_id == org_id,
                KnowledgeDocument.organization_id.is_(None),
            ),
            KnowledgeDocument.audience != "Staff",  # staff-only never shown to company users
            KnowledgeDocument.status == DocumentStatus.APPROVED,
            KnowledgeDocument.effective_date <= today,  # not yet effective excluded
            or_(
                KnowledgeDocument.expiry_date.is_(None),
                KnowledgeDocument.expiry_date >= today,  # expired excluded
            ),
        )
        .order_by(distance)
        .limit(top_k)
    )

    hits: list[Hit] = []
    for chunk, doc, dist in db.execute(stmt).all():
        hits.append(Hit(
            document=doc.title, section=chunk.section, version=doc.version,
            text=chunk.chunk_text, score=round(1.0 - float(dist), 4),
        ))

    confidence = _confidence(hits[0].score) if hits else "LOW"
    return Retrieval(hits=hits, confidence=confidence)
