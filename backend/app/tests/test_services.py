"""Focused tests for image payloads, quality checks, and report filtering."""

import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import ModuleType

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.lifecycle import sweep_expired_sessions
from app.ml.quality import validate_face_quality
from app.models import (
    AttendanceRecord,
    AttendanceSession,
    FaceEmbedding,
    Person,
    SystemSetting,
    User,
)
from app.services.attendance import attendance_rows
from app.services.audit import record_audit
from app.services.images import decode_image_payload
from app.services.privacy import purge_expired_data, remove_retained_images
from app.tests.conftest import create_auth_header


def test_decode_image_payload_accepts_data_urls_and_rejects_invalid() -> None:
    """Image decoding supports webcam data URLs and reports malformed input."""
    assert decode_image_payload("data:image/jpeg;base64,Y2Ft") == b"cam"
    assert decode_image_payload("Y2Ft") == b"cam"
    with pytest.raises(ValueError):
        decode_image_payload("not-base64!")
    with pytest.raises(ValueError):
        decode_image_payload("Y2Ft", max_bytes=2)


def test_quality_checks_reject_bounds_and_small_faces() -> None:
    """Image quality checks return explicit reasons before using OpenCV."""
    frame = type("Frame", (), {"shape": (200, 200, 3)})()
    assert (
        validate_face_quality(frame, (-1, 0, 100, 100)).reason == "invalid_face_bounds"
    )
    assert validate_face_quality(frame, (0, 0, 50, 50)).reason == "face_too_small"


class _FakeGray:
    """Minimal gray image exposing its mean brightness."""

    def __init__(self, brightness: float) -> None:
        """Store a fake average brightness."""
        self.brightness = brightness

    def mean(self) -> float:
        """Return the fake pixel average."""
        return self.brightness


class _FakeSharpness:
    """Minimal Laplacian result exposing its variance."""

    def __init__(self, sharpness: float) -> None:
        """Store a fake sharpness variance."""
        self.sharpness = sharpness

    def var(self) -> float:
        """Return the fake variance."""
        return self.sharpness


class _FakeFrame:
    """Array-like frame with a fixed shape and crop operation."""

    shape = (200, 200, 3)

    def __getitem__(self, _: object) -> "_FakeFrame":
        """Return a frame-shaped crop placeholder."""
        return self


class _FakeOpenCV(ModuleType):
    """OpenCV stub for deterministic quality-gate unit tests."""

    COLOR_BGR2GRAY = 1
    CV_64F = 2

    def __init__(self, brightness: float, sharpness: float) -> None:
        """Initialize fixed image-quality measurements."""
        super().__init__("cv2")
        self.brightness = brightness
        self.sharpness = sharpness

    def cvtColor(self, _: object, __: int) -> _FakeGray:
        """Return a fake grayscale image."""
        return _FakeGray(self.brightness)

    def Laplacian(self, _: object, __: int) -> _FakeSharpness:
        """Return a fake Laplacian measurement."""
        return _FakeSharpness(self.sharpness)


@pytest.mark.parametrize(
    ("brightness", "sharpness", "reason"),
    [(100, 30, None), (10, 30, "poor_lighting"), (100, 5, "image_too_blurry")],
)
def test_quality_checks_exposure_and_blur(
    brightness: float,
    sharpness: float,
    reason: str | None,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Image gate accepts sharp, lit faces and reports exposure or blur failures."""
    monkeypatch.setitem(sys.modules, "cv2", _FakeOpenCV(brightness, sharpness))
    result = validate_face_quality(_FakeFrame(), (0, 0, 120, 120))
    assert result.accepted is (reason is None)
    assert result.reason == reason


def test_attendance_filter_and_audit_helper(client: TestClient) -> None:
    """Attendance service filters rows and audit helper persists metadata."""
    headers = create_auth_header(client)
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        user = db.query(User).filter_by(username="test-admin").one()
        person = Person(
            external_id="filter-1",
            full_name="Filter Person",
            group_name="Group-B",
            consent_given=True,
        )
        session = AttendanceSession(
            course="Test",
            group_name="Group-B",
            starts_at=datetime.now(UTC) - timedelta(days=1),
            ends_at=datetime.now(UTC),
            created_by=user.id,
        )
        db.add_all([person, session])
        db.flush()
        record = AttendanceRecord(
            session_id=session.id,
            person_id=person.id,
            status="present",
            marked_at=datetime.now(UTC),
            confidence=0.8,
            liveness_passed=True,
        )
        db.add(record)
        record_audit(db, user.id, "test.action", person.id)
        db.commit()
        assert attendance_rows(db, group_name="Group-B") == [record]
        assert attendance_rows(db, group_name="missing") == []
    finally:
        generator.close()
    assert headers["Authorization"].startswith("Bearer ")


def test_retention_purge_removes_expired_rows_and_opt_in_images(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Retention removes old attendance, encrypted vectors, and retained frames."""
    headers = create_auth_header(client)
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    now = datetime.now(UTC)
    old = now - timedelta(days=100)
    person_id = str(uuid.uuid4())
    image_dir = tmp_path / "backend" / "data" / "retained_images" / person_id
    image_dir.mkdir(parents=True)
    (image_dir / "frame.jpg").write_bytes(b"private-frame")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        "app.services.privacy.get_settings",
        lambda: type("Settings", (), {"retention_days": 30})(),
    )
    try:
        user = db.query(User).filter_by(username="test-admin").one()
        person = Person(
            id=person_id,
            external_id="old-1",
            full_name="Old Person",
            group_name="Old",
            consent_given=True,
        )
        session = AttendanceSession(
            course="Old class",
            group_name="Old",
            starts_at=old - timedelta(hours=1),
            ends_at=old,
            created_by=user.id,
        )
        db.add_all([person, session, SystemSetting(key="retention_days", value="30")])
        db.flush()
        db.add(
            FaceEmbedding(
                person_id=person.id,
                encrypted_vector="encrypted",
                created_at=old,
            )
        )
        db.add(
            AttendanceRecord(
                session_id=session.id,
                person_id=person.id,
                status="present",
                marked_at=old,
                confidence=0.9,
                liveness_passed=True,
            )
        )
        db.commit()
        assert purge_expired_data(db, now) == {"attendance": 1, "embeddings": 1}
        db.commit()
        assert db.scalars(select(AttendanceRecord)).all() == []
        assert db.scalars(select(FaceEmbedding)).all() == []
        assert not image_dir.exists()
    finally:
        generator.close()
    assert headers["Authorization"].startswith("Bearer ")


def test_retained_image_deletion_is_scoped_to_one_person(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Retained image deletion touches only its UUID-named person directory."""
    person_id = str(uuid.uuid4())
    target = tmp_path / "backend" / "data" / "retained_images" / person_id
    other = target.parent / str(uuid.uuid4())
    target.mkdir(parents=True)
    other.mkdir()
    (target / "sample.png").write_bytes(b"frame")
    (other / "sample.png").write_bytes(b"other")
    monkeypatch.chdir(tmp_path)
    remove_retained_images(person_id)
    assert not target.exists()
    assert (other / "sample.png").exists()


def test_expired_session_sweeper_creates_absent_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scheduled close-out fills absent records and is idempotent."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    monkeypatch.setattr("app.core.lifecycle.SessionLocal", factory)
    now = datetime.now(UTC)
    with factory() as db:
        user = User(username="sweeper", password_hash="hash", role="admin")
        person = Person(
            external_id="sweep-1",
            full_name="Sweep Person",
            group_name="Sweep",
            consent_given=True,
        )
        db.add_all([user, person])
        db.flush()
        session = AttendanceSession(
            course="Sweep course",
            group_name="Sweep",
            starts_at=now - timedelta(hours=2),
            ends_at=now - timedelta(hours=1),
            created_by=user.id,
        )
        db.add(session)
        db.commit()
    assert sweep_expired_sessions(now) == 1
    assert sweep_expired_sessions(now) == 0
    with factory() as db:
        rows = db.scalars(select(AttendanceRecord)).all()
        assert len(rows) == 1 and rows[0].status == "absent"
    engine.dispose()
