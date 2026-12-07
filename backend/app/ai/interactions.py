"""Record every AI call: an ``ai_interaction`` row plus an ``AI_CALL`` audit entry.

The question is PII-masked before it is stored; the response and sources are kept for evidence and
evaluation. Written in the same transaction as the response, so the audit trail and the interaction
log never disagree. Latency is measured by the caller.
"""

from typing import Any

from sqlalchemy.orm import Session

from app.ai.models import AiInteraction
from app.audit.masking import mask_text
from app.audit.record import record


def record_ai_call(
    db: Session,
    *,
    user_id: int,
    organization_id: int,
    module: str,  # AI_A / AI_B
    question: str,
    response: dict[str, Any],
    sources: list | None,
    confidence: str | None,
    latency_ms: int,
    request_id: str | None = None,
) -> AiInteraction:
    """Persist the interaction + an AI_CALL audit row (caller commits)."""
    interaction = AiInteraction(
        user_id=user_id,
        organization_id=organization_id,
        module=module,
        question_masked=mask_text(question),
        response_json=response,
        sources=sources,
        confidence=confidence,
        latency_ms=latency_ms,
    )
    db.add(interaction)
    db.flush()
    record(
        db, actor_id=str(user_id), action="AI_CALL", entity="ai_interaction",
        entity_id=str(interaction.id), organization_id=organization_id, request_id=request_id,
        after={"module": module, "confidence": confidence, "latencyMs": latency_ms},
    )
    return interaction
