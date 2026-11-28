"""Attendance lookup, marking, and report helpers."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AttendanceRecord, AttendanceSession, FaceEmbedding, Person


def load_known_embeddings(
    db: Session, group_name: str | None = None
) -> dict[str, list[list[float]]]:
    """Decrypt vectors for the current class, or all classes when unspecified."""
    from app.services.biometrics import decrypt_embedding

    known: dict[str, list[list[float]]] = {}
    statement = select(FaceEmbedding)
    if group_name:
        statement = statement.join(Person).where(Person.group_name == group_name)
    rows = db.scalars(statement).all()
    for row in rows:
        known.setdefault(row.person_id, []).append(
            decrypt_embedding(row.encrypted_vector)
        )
    return known


def mark_present(
    db: Session,
    session: AttendanceSession,
    person: Person,
    confidence: float,
    now: datetime | None = None,
) -> tuple[AttendanceRecord, bool]:
    """Mark a person once per session, honoring duplicate cooldown."""
    current = now or datetime.now(UTC)
    existing = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.person_id == person.id,
        )
    )
    if existing is not None:
        marked_at = existing.marked_at
        if marked_at.tzinfo is None:
            marked_at = marked_at.replace(tzinfo=UTC)
        if (
            current - marked_at
        ).total_seconds() < get_settings().duplicate_cooldown_seconds:
            return existing, False
        existing.marked_at = current
        existing.confidence = confidence
        db.commit()
        db.refresh(existing)
        return existing, False
    starts_at = session.starts_at
    if starts_at.tzinfo is None:
        starts_at = starts_at.replace(tzinfo=UTC)
    late_after = starts_at + timedelta(minutes=get_settings().attendance_late_minutes)
    status = "late" if current > late_after else "present"
    record = AttendanceRecord(
        session_id=session.id,
        person_id=person.id,
        status=status,
        marked_at=current,
        confidence=confidence,
        liveness_passed=True,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record, True


def attendance_rows(
    db: Session,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    group_name: str | None = None,
    person_id: str | None = None,
) -> list[AttendanceRecord]:
    """Return attendance records matching report filters."""
    statement = select(AttendanceRecord).join(
        AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id
    )
    if date_from is not None:
        statement = statement.where(AttendanceSession.starts_at >= date_from)
    if date_to is not None:
        statement = statement.where(AttendanceSession.starts_at <= date_to)
    if group_name:
        statement = statement.where(AttendanceSession.group_name == group_name)
    if person_id:
        statement = statement.where(AttendanceRecord.person_id == person_id)
    return list(db.scalars(statement.order_by(AttendanceRecord.marked_at.desc())).all())
