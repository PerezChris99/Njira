from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import OperatorPrincipal
from app.models.audit_event import AuditEvent
from app.middleware.client_ip import get_client_address


async def record_audit(
    db: AsyncSession,
    actor: OperatorPrincipal | None,
    *,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    details: dict | None = None,
    request: Request | None = None,
) -> AuditEvent:
    """Add immutable audit evidence to the caller's current transaction."""
    remote_ip = None
    request_id = None
    if request is not None:
        remote_ip = get_client_address(request)
        request_id = request.headers.get("x-request-id")
        if request_id and len(request_id) > 128:
            request_id = None

    event = AuditEvent(
        actor_operator_id=actor.id if actor else None,
        actor_email=actor.email if actor else "system",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        request_id=request_id,
        remote_ip=remote_ip,
        details=details or {},
    )
    db.add(event)
    return event
