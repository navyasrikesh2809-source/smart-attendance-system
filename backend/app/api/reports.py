"""Attendance reports, summaries, export, and privacy administration."""

import csv
import io
from collections import defaultdict
from datetime import UTC, date, datetime, time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    AuditLog,
    Person,
    SystemSetting,
    User,
)
from app.schemas.attendance import AttendanceResponse
from app.services.attendance import attendance_rows
from app.services.audit import record_audit

router = APIRouter(tags=["reports"])


@router.get("/attendance", response_model=list[AttendanceResponse])
def get_attendance(
    date_from: date | None = None,
    date_to: date | None = None,
    group_name: str | None = None,
    person_id: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[AttendanceRecord]:
    """Return filtered attendance rows for teachers and administrators."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=422, detail="date_from must not be after date_to"
        )
    start = datetime.combine(date_from, time.min, UTC) if date_from else None
    end = datetime.combine(date_to, time.max, UTC) if date_to else None
    return attendance_rows(db, start, end, group_name, person_id)


@router.get("/reports/summary")
def report_summary(
    period: str = "daily",
    group_name: str | None = None,
    alert_threshold: float = 75,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> dict[str, object]:
    """Build daily or monthly attendance counts and per-person rates."""
    if period not in {"daily", "monthly"}:
        raise HTTPException(status_code=422, detail="period must be daily or monthly")
    records = attendance_rows(db, group_name=group_name)
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in records:
        session = db.get(AttendanceSession, row.session_id)
        if session is not None:
            stamp = session.starts_at
            bucket = stamp.strftime("%Y-%m" if period == "monthly" else "%Y-%m-%d")
            counts[bucket][row.status] += 1
    people = db.scalars(select(Person)).all()
    totals: dict[str, int] = defaultdict(int)
    attended: dict[str, int] = defaultdict(int)
    completed_sessions: set[str] = set()
    sessions = db.scalars(select(AttendanceSession)).all()
    now = datetime.now(UTC)
    for session in sessions:
        ends_at = session.ends_at
        if ends_at.tzinfo is None:
            ends_at = ends_at.replace(tzinfo=UTC)
        if ends_at > now or (group_name and group_name != session.group_name):
            continue
        completed_sessions.add(session.id)
        for person in people:
            if person.group_name == session.group_name:
                totals[person.id] += 1
    for row in records:
        if row.session_id in completed_sessions and row.status in {"present", "late"}:
            attended[row.person_id] += 1
    rates = {
        person.id: round(100 * attended[person.id] / total, 2)
        for person in people
        if (total := totals[person.id]) > 0
    }
    if not 0 <= alert_threshold <= 100:
        raise HTTPException(
            status_code=422, detail="alert_threshold must be between 0 and 100"
        )
    alerts = [
        {"person_id": person_id, "percentage": percentage}
        for person_id, percentage in rates.items()
        if percentage < alert_threshold
    ]
    return {
        "period": period,
        "counts": dict(counts),
        "attendance_percent": rates,
        "low_attendance": alerts,
    }


@router.get("/attendance/export.csv")
def export_attendance(
    date_from: date | None = None,
    date_to: date | None = None,
    group_name: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> StreamingResponse:
    """Export filtered attendance with person and course labels as CSV."""
    rows = get_attendance(date_from, date_to, group_name, None, db, _)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        ["person_id", "name", "group", "course", "status", "marked_at", "confidence"]
    )
    for row in rows:
        person = db.get(Person, row.person_id)
        session = db.get(AttendanceSession, row.session_id)
        writer.writerow(
            [
                row.person_id,
                person.full_name if person else "",
                person.group_name if person else "",
                session.course if session else "",
                row.status,
                row.marked_at.isoformat(),
                row.confidence,
            ]
        )
    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=attendance.csv"},
    )


@router.get("/attendance/export.xlsx")
def export_attendance_excel(
    date_from: date | None = None,
    date_to: date | None = None,
    group_name: str | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Export filtered attendance rows as a spreadsheet workbook."""
    rows = get_attendance(date_from, date_to, group_name, None, db, user)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Attendance"
    sheet.append(
        ["Person ID", "Name", "Group", "Course", "Status", "Marked At", "Confidence"]
    )
    for row in rows:
        person = db.get(Person, row.person_id)
        session = db.get(AttendanceSession, row.session_id)
        sheet.append(
            [
                row.person_id,
                person.full_name if person else "",
                person.group_name if person else "",
                session.course if session else "",
                row.status,
                row.marked_at.isoformat(),
                row.confidence,
            ]
        )
    buffer = io.BytesIO()
    workbook.save(buffer)
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=attendance.xlsx"},
    )


@router.get("/privacy/retention")
def read_retention(
    db: Session = Depends(get_db), _: User = Depends(require_admin)
) -> dict[str, int]:
    """Read the persisted retention period or its environment default."""
    setting = db.get(SystemSetting, "retention_days")
    days = int(setting.value) if setting else get_settings().retention_days
    return {"retention_days": days}


@router.put("/privacy/retention")
def update_retention(
    retention_days: int,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> dict[str, int]:
    """Update the retention policy to a bounded positive day count."""
    if not 1 <= retention_days <= 3650:
        raise HTTPException(
            status_code=422, detail="retention_days must be between 1 and 3650"
        )
    setting = db.get(SystemSetting, "retention_days")
    if setting is None:
        setting = SystemSetting(key="retention_days", value=str(retention_days))
        db.add(setting)
    else:
        setting.value = str(retention_days)
    record_audit(
        db, actor.id, "privacy.retention_updated", None, {"days": str(retention_days)}
    )
    db.commit()
    return {"retention_days": retention_days}


@router.get("/admin/audit")
def list_audit_logs(
    limit: int = 100,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> list[dict[str, object]]:
    """Return the most recent administrative audit entries."""
    bounded_limit = min(max(limit, 1), 500)
    entries = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc()).limit(bounded_limit)
    ).all()
    return [
        {
            "id": entry.id,
            "action": entry.action,
            "subject_id": entry.subject_id,
            "created_at": entry.created_at,
        }
        for entry in entries
    ]
