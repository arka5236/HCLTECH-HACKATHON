"""Ingest the Markdown knowledge base into ``knowledge_document`` + ``document_chunk``.

Each file has simple ``key: value`` frontmatter and is split into chunks on ``##`` headings. Every
chunk is embedded (same embedder as query time) and stored with denormalized metadata for
filter-first retrieval: organization (NULL = global), audience, version, effective/expiry dates.
Run with ``python -m app.ai.ingest``; also called from the seed so the demo DB is query-ready.
"""

from datetime import date, datetime
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.ai.embeddings import Embedder, get_embedder
from app.ai.models import DocumentChunk, KnowledgeDocument
from app.core.enums import DocumentStatus
from app.organization.models import Organization

KB_DIR = Path(__file__).parent / "kb"


def _parse_date(value: str | None) -> date | None:
    value = (value or "").strip()
    return datetime.strptime(value, "%Y-%m-%d").date() if value else None


def _parse_file(text: str) -> tuple[dict, list[tuple[str, str]]]:
    """Return (frontmatter dict, [(section_heading, chunk_text), ...])."""
    meta: dict[str, str] = {}
    body = text
    if text.startswith("---"):
        _, fm, body = text.split("---", 2)
        for line in fm.strip().splitlines():
            if ":" in line:
                key, _, val = line.partition(":")
                meta[key.strip()] = val.strip()

    sections: list[tuple[str, str]] = []
    heading = None
    buffer: list[str] = []
    for line in body.splitlines():
        if line.startswith("## "):
            if heading is not None:
                sections.append((heading, "\n".join(buffer).strip()))
            heading = line[3:].strip()
            # End the heading with a period so it is its own sentence, not glued to the body.
            buffer = [heading if heading.endswith(".") else heading + "."]
        elif heading is not None:
            buffer.append(line)
    if heading is not None:
        sections.append((heading, "\n".join(buffer).strip()))
    return meta, sections


def ingest_all(db: Session, embedder: Embedder | None = None) -> int:
    """Clear and re-ingest every KB file. Returns the number of chunks written. Caller commits."""
    embedder = embedder or get_embedder()
    db.execute(delete(DocumentChunk))
    db.execute(delete(KnowledgeDocument))
    db.flush()

    org_by_code = {
        code: oid for code, oid in db.execute(
            select(Organization.org_code, Organization.id)
        ).all()
    }

    chunk_count = 0
    for path in sorted(KB_DIR.glob("*.md")):
        meta, sections = _parse_file(path.read_text(encoding="utf-8"))
        org_code = meta.get("organization", "").strip()
        org_id = org_by_code.get(org_code) if org_code and org_code != "ALL" else None

        doc = KnowledgeDocument(
            title=meta["title"],
            doc_type=meta.get("docType", "Policy"),
            version=meta.get("version", ""),
            effective_date=_parse_date(meta.get("effectiveDate")) or date(2026, 1, 1),
            expiry_date=_parse_date(meta.get("expiryDate")),
            organization_id=org_id,
            audience=meta.get("audience", "All"),
            status=DocumentStatus.APPROVED,
            source_file=path.name,
        )
        db.add(doc)
        db.flush()

        for heading, chunk_text in sections:
            db.add(DocumentChunk(
                document_id=doc.id,
                section=heading,
                chunk_text=chunk_text,
                embedding=embedder.embed(chunk_text),
                token_count=len(chunk_text.split()),
                meta={
                    "organizationId": org_id,
                    "audience": doc.audience,
                    "docType": doc.doc_type,
                    "version": doc.version,
                    "title": doc.title,
                    "section": heading,
                    "effectiveDate": doc.effective_date.isoformat(),
                    "expiryDate": doc.expiry_date.isoformat() if doc.expiry_date else None,
                    "status": doc.status,
                },
            ))
            chunk_count += 1
    db.flush()
    return chunk_count


if __name__ == "__main__":
    from app.core.db import SessionLocal

    session = SessionLocal()
    try:
        n = ingest_all(session)
        session.commit()
        print(f"Ingested {n} chunks from {KB_DIR}")
    finally:
        session.close()
