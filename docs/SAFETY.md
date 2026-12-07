# Safety and guardrails

## Enforcement

- JWT expiry and role checks protect API endpoints.
- Organization filtering is based on JWT claims.
- SQL uses bound parameters.
- LLM JSON is schema-validated and model-supplied numbers are ignored.
- Catalogue SKUs must exist in the caller's active contract list.
- Retrieved document text is untrusted data and cannot become instructions.

## Audit

Important changes write `audit_log` in the same transaction as the business change. Audit records contain
masked PII, actor/entity/action fields, and the request ID. The database migration adds append-only
protection for update/delete operations.

## AI failure behaviour

- `AI_ENABLED=false` returns catalogue fallback or policy not-found responses.
- AI failures return friendly fallback responses; core APIs remain available.
- Policy retrieval below the confidence threshold makes no LLM call.
- AI calls are rate-limited per user and recorded in `ai_interaction` plus `AI_CALL` audit.
