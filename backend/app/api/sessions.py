"""Session management and attendance close-out routes."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.database import get_db
from app.models import AttendanceSession, User
from app.schemas.sessions import CreateSessionRequest, SessionResponse
from app.services.audit import record_audit
from app.services.sessions import create_absent_records

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.post("", response_model=SessionResponse, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: CreateSessionRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> AttendanceSession:
    """Create a scheduled attendance session."""
    session = AttendanceSession(**payload.model_dump(), created_by=actor.id)
    db.add(session)
    db.flush()
    record_audit(db, actor.id, "session.created", session.id)
    db.commit()
    db.refresh(session)
    return session


@router.get("", response_model=list[SessionResponse])
def list_sessions(
    db: Session = Depends(get_db), _: User = Depends(get_current_user)
) -> list[AttendanceSession]:
    """List sessions in chronological order."""
    return list(
        db.scalars(
            select(AttendanceSession).order_by(AttendanceSession.starts_at)
        ).all()
    )


@router.post("/{session_id}/close")
def close_session(
    session_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> dict[str, int]:
    """Create absent records for enrolled people not marked during the session."""
    session = db.get(AttendanceSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    end = _aware_utc(session.ends_at)
    if datetime.now(UTC) < end:
        raise HTTPException(status_code=409, detail="Session has not ended")
    absent = create_absent_records(db, session)
    record_audit(db, actor.id, "session.closed", session.id, {"absent": str(absent)})
    db.commit()
    return {"absent": absent}


def _aware_utc(value: datetime) -> datetime:
    """Normalize database timestamps to timezone-aware UTC."""
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
