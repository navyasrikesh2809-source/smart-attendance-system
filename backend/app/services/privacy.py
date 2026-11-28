"""Privacy cleanup and retention policy helpers."""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import AttendanceRecord, FaceEmbedding, SystemSetting
from app.services.audit import record_audit


def remove_retained_images(person_id: str) -> None:
    """Remove only directly retained image files for one generated person ID."""
    UUID(person_id)
    person_dir = Path("backend") / "data" / "retained_images" / person_id
    if not person_dir.is_dir():
        return
    for path in person_dir.iterdir():
        if path.is_file() and path.suffix.lower() in {".jpg", ".jpeg", ".png"}:
            path.unlink()
    person_dir.rmdir()


def purge_expired_data(db: Session, now: datetime | None = None) -> dict[str, int]:
    """Purge attendance and biometrics older than the active retention window."""
    current = now or datetime.now(UTC)
    setting = db.get(SystemSetting, "retention_days")
    days = int(setting.value) if setting else get_settings().retention_days
    cutoff = current - timedelta(days=days)
    old_person_ids = set(
        db.scalars(
            select(FaceEmbedding.person_id).where(FaceEmbedding.created_at < cutoff)
        ).all()
    )
    attendance_count = (
        db.query(AttendanceRecord)
        .filter(AttendanceRecord.marked_at < cutoff)
        .delete(synchronize_session=False)
    )
    embedding_count = (
        db.query(FaceEmbedding)
        .filter(FaceEmbedding.created_at < cutoff)
        .delete(synchronize_session=False)
    )
    for person_id in old_person_ids:
        remove_retained_images(person_id)
    if attendance_count or embedding_count:
        record_audit(
            db,
            None,
            "privacy.retention_purge",
            None,
            {"attendance": str(attendance_count), "embeddings": str(embedding_count)},
        )
    return {"attendance": attendance_count, "embeddings": embedding_count}
