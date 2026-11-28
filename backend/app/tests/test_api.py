"""People, session, privacy, and report endpoint tests."""

import base64
from collections.abc import Generator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import AttendanceRecord, AttendanceSession, FaceEmbedding, User
from app.services.biometrics import encrypt_embedding
from app.tests.conftest import create_auth_header


def _session_for(
    client: TestClient,
) -> tuple[Generator[Session, None, None], Session]:
    """Open one database session from the test application's override."""
    generator = client.app.dependency_overrides[get_db]()
    return generator, next(generator)


def _create_person(client: TestClient, headers: dict[str, str]) -> str:
    """Register a consenting fixture person and return its identifier."""
    response = client.post(
        "/api/v1/people",
        json={
            "external_id": "student-1",
            "full_name": "Avery Student",
            "group_name": "CS-A",
            "consent_given": True,
        },
        headers=headers,
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_people_require_consent_and_can_be_read(client: TestClient) -> None:
    """People endpoints require consent for registration and auth for reads."""
    headers = create_auth_header(client)
    denied = client.post(
        "/api/v1/people",
        json={
            "external_id": "student-x",
            "full_name": "No Consent",
            "group_name": "CS-A",
            "consent_given": False,
        },
        headers=headers,
    )
    assert denied.status_code == 422
    person_id = _create_person(client, headers)
    assert client.get("/api/v1/people").status_code == 401
    assert client.get("/api/v1/people", headers=headers).json()[0]["id"] == person_id
    assert client.get(f"/api/v1/people/{person_id}", headers=headers).status_code == 200
    assert client.get("/api/v1/people/missing", headers=headers).status_code == 404


def test_enrollment_encrypts_samples_and_rejects_bad_sample_count(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Enrollment accepts 5-10 samples and stores encrypted vectors only."""
    headers = create_auth_header(client)
    person_id = _create_person(client, headers)
    samples = [base64.b64encode(b"ephemeral-frame").decode("ascii")] * 5
    monkeypatch.setattr("app.api.people.engine.extract", lambda _: [0.1, 0.2])
    insufficient = client.post(
        f"/api/v1/people/{person_id}/enroll",
        json={"samples": samples[:4]},
        headers=headers,
    )
    assert insufficient.status_code == 422
    invalid_sample = client.post(
        f"/api/v1/people/{person_id}/enroll",
        json={"samples": ["not-base64"] * 5},
        headers=headers,
    )
    assert invalid_sample.status_code == 422
    enrolled = client.post(
        f"/api/v1/people/{person_id}/enroll",
        json={"samples": samples},
        headers=headers,
    )
    assert enrolled.status_code == 200
    assert enrolled.json()["stored_samples"] == 5
    generator, db = _session_for(client)
    try:
        vectors = db.scalars(select(FaceEmbedding)).all()
        assert len(vectors) == 5
        assert all("ephemeral-frame" not in row.encrypted_vector for row in vectors)
    finally:
        generator.close()


def test_biometric_deletion_and_right_to_erasure(client: TestClient) -> None:
    """Privacy endpoints delete biometrics independently or erase a person."""
    headers = create_auth_header(client)
    person_id = _create_person(client, headers)
    generator, db = _session_for(client)
    try:
        db.add(
            FaceEmbedding(
                person_id=person_id, encrypted_vector=encrypt_embedding([1, 0])
            )
        )
        db.commit()
    finally:
        generator.close()
    removed = client.delete(f"/api/v1/people/{person_id}/biometrics", headers=headers)
    assert removed.status_code == 204
    generator, db = _session_for(client)
    try:
        assert db.scalars(select(FaceEmbedding)).all() == []
    finally:
        generator.close()
    erased = client.delete(f"/api/v1/people/{person_id}", headers=headers)
    assert erased.status_code == 204
    assert client.get(f"/api/v1/people/{person_id}", headers=headers).status_code == 404


def test_sessions_create_list_validate_and_close(client: TestClient) -> None:
    """Session creation validates time bounds and close-out creates absences."""
    headers = create_auth_header(client)
    person_id = _create_person(client, headers)
    invalid = client.post(
        "/api/v1/sessions",
        json={
            "course": "Algorithms",
            "group_name": "CS-A",
            "starts_at": "2026-01-01T11:00:00Z",
            "ends_at": "2026-01-01T10:00:00Z",
        },
        headers=headers,
    )
    assert invalid.status_code == 422
    missing_timezone = client.post(
        "/api/v1/sessions",
        json={
            "course": "Algorithms",
            "group_name": "CS-A",
            "starts_at": "2026-01-01T10:00:00",
            "ends_at": "2026-01-01T11:00:00",
        },
        headers=headers,
    )
    assert missing_timezone.status_code == 422
    created = client.post(
        "/api/v1/sessions",
        json={
            "course": "Algorithms",
            "group_name": "CS-A",
            "starts_at": "2026-01-01T10:00:00Z",
            "ends_at": "2026-01-01T11:00:00Z",
        },
        headers=headers,
    )
    assert created.status_code == 201
    assert len(client.get("/api/v1/sessions", headers=headers).json()) == 1
    session_id = created.json()["id"]
    assert client.post(f"/api/v1/sessions/{session_id}/close").status_code == 401
    closed = client.post(f"/api/v1/sessions/{session_id}/close", headers=headers)
    assert closed.status_code == 200
    assert closed.json() == {"absent": 1}
    generator, db = _session_for(client)
    try:
        record = db.scalar(
            select(AttendanceRecord).where(AttendanceRecord.person_id == person_id)
        )
        assert record is not None and record.status == "absent"
    finally:
        generator.close()


def _insert_attendance(client: TestClient, headers: dict[str, str]) -> tuple[str, str]:
    """Insert one historical attendance row for report endpoint tests."""
    person_id = _create_person(client, headers)
    generator, db = _session_for(client)
    try:
        user = db.scalar(select(User).where(User.username == "test-admin"))
        session = AttendanceSession(
            course="Networks",
            group_name="CS-A",
            starts_at=datetime.now(UTC) - timedelta(hours=2),
            ends_at=datetime.now(UTC) - timedelta(hours=1),
            created_by=user.id,
        )
        db.add(session)
        db.flush()
        db.add(
            AttendanceRecord(
                session_id=session.id,
                person_id=person_id,
                status="present",
                marked_at=datetime.now(UTC),
                confidence=0.93,
                liveness_passed=True,
            )
        )
        db.commit()
        return person_id, session.id
    finally:
        generator.close()


def test_reports_filter_export_summary_and_privacy_settings(client: TestClient) -> None:
    """Report, CSV export, retention, and audit endpoints return useful data."""
    headers = create_auth_header(client)
    person_id, _session_id = _insert_attendance(client, headers)
    generator, db = _session_for(client)
    try:
        user = db.scalar(select(User).where(User.username == "test-admin"))
        future = datetime.now(UTC) + timedelta(days=1)
        db.add(
            AttendanceSession(
                course="Future",
                group_name="CS-A",
                starts_at=future,
                ends_at=future + timedelta(hours=1),
                created_by=user.id,
            )
        )
        db.commit()
    finally:
        generator.close()
    other_person = client.post(
        "/api/v1/people",
        json={
            "external_id": "student-2",
            "full_name": "Second Student",
            "group_name": "CS-A",
            "consent_given": True,
        },
        headers=headers,
    ).json()["id"]
    report = client.get(
        f"/api/v1/attendance?group_name=CS-A&person_id={person_id}", headers=headers
    )
    assert report.status_code == 200
    assert len(report.json()) == 1
    assert (
        client.get(
            "/api/v1/attendance?date_from=2026-02-01&date_to=2026-01-01",
            headers=headers,
        ).status_code
        == 422
    )
    export = client.get("/api/v1/attendance/export.csv", headers=headers)
    assert export.status_code == 200
    assert "Networks" in export.text
    excel = client.get("/api/v1/attendance/export.xlsx", headers=headers)
    assert excel.status_code == 200
    assert "spreadsheetml" in excel.headers["content-type"]
    summary = client.get("/api/v1/reports/summary?period=monthly", headers=headers)
    assert summary.json()["attendance_percent"][person_id] == 100
    assert summary.json()["attendance_percent"][other_person] == 0
    assert any(
        alert["person_id"] == other_person
        for alert in summary.json()["low_attendance"]
    )
    assert (
        client.get("/api/v1/reports/summary?period=yearly", headers=headers).status_code
        == 422
    )
    assert client.get("/api/v1/privacy/retention").status_code == 401
    assert (
        client.get("/api/v1/privacy/retention", headers=headers).json()[
            "retention_days"
        ]
        == 365
    )
    assert (
        client.put(
            "/api/v1/privacy/retention?retention_days=0", headers=headers
        ).status_code
        == 422
    )
    updated = client.put(
        "/api/v1/privacy/retention?retention_days=180", headers=headers
    )
    assert updated.json() == {"retention_days": 180}
    logs = client.get("/api/v1/admin/audit", headers=headers)
    assert logs.status_code == 200 and len(logs.json()) >= 2
    assert client.get("/api/v1/admin/audit").status_code == 401


def test_session_close_not_found_and_not_ended(client: TestClient) -> None:
    """Close-out rejects unknown sessions and sessions that have not ended."""
    headers = create_auth_header(client)
    assert (
        client.post("/api/v1/sessions/missing/close", headers=headers).status_code
        == 404
    )
    generator, db = _session_for(client)
    try:
        user = db.scalar(select(User).where(User.username == "test-admin"))
        session = AttendanceSession(
            course="Current",
            group_name="CS-A",
            starts_at=datetime.now(UTC),
            ends_at=datetime.now(UTC) + timedelta(hours=1),
            created_by=user.id,
        )
        db.add(session)
        db.commit()
        session_id = session.id
    finally:
        generator.close()
    response = client.post(f"/api/v1/sessions/{session_id}/close", headers=headers)
    assert response.status_code == 409
