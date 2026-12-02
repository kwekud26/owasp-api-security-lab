from datetime import timezone

from app.models.records import AuditEvent


def record(db, request, kind, outcome="allowed", resource_id=None):
    actor = getattr(request.state, "actor", None)
    db.add(AuditEvent(
        type=kind, outcome=outcome, user_id=actor.id if actor else None,
        tenant_id=actor.tenant_id if actor else None, resource_id=resource_id,
        request_id=request.state.request_id,
    ))


def utc_view(event):
    # SQLite returns naive timestamps even for timezone-aware SQLAlchemy columns.
    if event.timestamp.tzinfo is None:
        event.timestamp = event.timestamp.replace(tzinfo=timezone.utc)
    return event
