"""Scheduled session close-out helpers."""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AttendanceRecord, AttendanceSession, Person


def create_absent_records(db: Session, session: AttendanceSession) -> int:
    """Create missing absent rows for all people in the session's group."""
    people = db.scalars(
        select(Person).where(Person.group_name == session.group_name)
    ).all()
    marked = set(
        db.scalars(
            select(AttendanceRecord.person_id).where(
                AttendanceRecord.session_id == session.id
            )
        ).all()
    )
    missing = [person for person in people if person.id not in marked]
    db.add_all(
        [
            AttendanceRecord(
                session_id=session.id,
                person_id=person.id,
                status="absent",
                marked_at=datetime.now(UTC),
                confidence=0.0,
                liveness_passed=False,
            )
            for person in missing
        ]
    )
    return len(missing)
