# Architecture

## Components

- React 19 + Vite frontend
- FastAPI backend under `/api/v1`
- PostgreSQL 16 + pgvector
- SQLAlchemy 2 and Alembic
- LangGraph for the buying-assistant pipeline
- Stateless JWT authentication

```text
Browser
  -> React/Vite
  -> /api/v1
  -> FastAPI routers
       -> auth/company scope
       -> business rules / SQLAlchemy
       -> PostgreSQL or pgvector
       -> audit_log + ai_interaction
```

## Data flow

1. JWT claims provide `userId`, `organizationId`, and role/approver level.
2. Catalogue and document queries remain company-scoped.
3. Money, GST, tier pricing, budget, approval route, and three-way match are calculated in Python.
4. LLM output is limited to routing, extraction, reasons, and grounded policy answers.
5. Business changes and audit evidence are committed in the same database transaction.

## AI-A pipeline

`router -> extract_needs -> clarification or catalogue lookup -> Python pricing/budget -> reasons`

## AI-B pipeline

`filter approved/effective org documents -> cosine retrieval -> confidence floor -> grounded answer`

The company and expiry filters execute in SQL before vector ranking.
