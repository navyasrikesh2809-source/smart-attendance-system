"""Audit event creation helpers."""

import json

from sqlalchemy.orm import Session

from app.models import AuditLog


def record_audit(
    db: Session,
    actor_id: str | None,
    action: str,
    subject_id: str | None,
    details: dict[str, str] | None = None,
) -> None:
    """Persist an audit event without biometric payloads."""
    db.add(
        AuditLog(
            actor_id=actor_id,
            action=action,
            subject_id=subject_id,
            details=json.dumps(details or {}, separators=(",", ":")),
        )
    )
