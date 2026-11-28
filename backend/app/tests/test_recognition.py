"""Recognition websocket and attendance service tests."""

import base64
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.database import get_db
from app.core.security import decode_access_token
from app.ml.liveness import Challenge
from app.models import AttendanceRecord, AttendanceSession, FaceEmbedding, Person
from app.services.attendance import load_known_embeddings, mark_present
from app.services.biometrics import encrypt_embedding
from app.tests.conftest import create_auth_header


def _insert_recognition_fixture(client: TestClient) -> tuple[str, str, str]:
    """Create an authenticated user, enrolled person, and active class session."""
    header = create_auth_header(client)
    token = header["Authorization"].split()[-1]
    user_id = decode_access_token(token)["sub"]
    now = datetime.now(UTC)
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    person = Person(
        external_id="face-1",
        full_name="Face Student",
        group_name="ML-A",
        consent_given=True,
    )
    session = AttendanceSession(
        course="Vision",
        group_name="ML-A",
        starts_at=now - timedelta(minutes=5),
        ends_at=now + timedelta(minutes=30),
        created_by=user_id,
    )
    try:
        db.add_all([person, session])
        db.flush()
        db.add(
            FaceEmbedding(
                person_id=person.id,
                encrypted_vector=encrypt_embedding([1.0, 0.0]),
            )
        )
        db.commit()
        return header["Authorization"], session.id, person.id
    finally:
        generator.close()


def test_websocket_marks_only_a_recognized_live_face(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A matching face must pass its challenge before a record is created."""
    authorization, session_id, person_id = _insert_recognition_fixture(client)
    monkeypatch.setattr(
        "app.api.recognition.choose_challenge", lambda: Challenge.TURN_LEFT
    )
    monkeypatch.setattr("app.api.recognition.engine.extract", lambda _: [1.0, 0.0])
    monkeypatch.setattr("app.api.recognition._measure_liveness", lambda _: (0.3, -0.25))
    with client.websocket_connect("/api/v1/ws/recognize") as websocket:
        websocket.send_json(
            {"token": authorization.split()[-1], "session_id": session_id}
        )
        assert websocket.receive_json()["challenge"] == "turn_left"
        image = base64.b64encode(b"frame").decode("ascii")
        for _ in range(3):
            websocket.send_json({"frame": image})
        result = websocket.receive_json()
        assert result["type"] == "attendance"
        assert result["person_id"] == person_id
        assert result["liveness_passed"] is True
        assert result["created"] is True


def test_websocket_rejects_invalid_authentication(client: TestClient) -> None:
    """A websocket stream is closed when its first message has no valid token."""
    with client.websocket_connect("/api/v1/ws/recognize") as websocket:
        websocket.send_json({"token": "invalid", "session_id": "missing"})
        with pytest.raises(WebSocketDisconnect):
            websocket.receive_json()


def test_load_known_embeddings_decrypts_vectors(client: TestClient) -> None:
    """Recognition loads decrypted vectors keyed by person identifier."""
    authorization, _, person_id = _insert_recognition_fixture(client)
    assert authorization.startswith("Bearer ")
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        assert load_known_embeddings(db) == {person_id: [[1.0, 0.0]]}
        assert load_known_embeddings(db, "ML-A") == {person_id: [[1.0, 0.0]]}
        assert load_known_embeddings(db, "ML-B") == {}
    finally:
        generator.close()


def test_mark_present_is_idempotent_with_configurable_cooldown(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Repeated detections keep one row and refresh only after cooldown."""
    from types import SimpleNamespace

    import app.services.attendance as attendance_service

    authorization, session_id, person_id = _insert_recognition_fixture(client)
    assert authorization
    monkeypatch.setattr(
        attendance_service,
        "get_settings",
        lambda: SimpleNamespace(
            duplicate_cooldown_seconds=30, attendance_late_minutes=10
        ),
    )
    generator = client.app.dependency_overrides[get_db]()
    db = next(generator)
    try:
        session = db.get(AttendanceSession, session_id)
        person = db.get(Person, person_id)
        first_time = datetime.now(UTC)
        first, created = mark_present(db, session, person, 0.9, first_time)
        assert created is True
        second, created_again = mark_present(
            db, session, person, 0.8, first_time + timedelta(seconds=10)
        )
        assert created_again is False
        assert second.marked_at == first.marked_at
        refreshed, created_later = mark_present(
            db, session, person, 0.85, first_time + timedelta(seconds=40)
        )
        assert created_later is False
        assert refreshed.confidence == 0.85
        assert db.query(AttendanceRecord).filter_by(session_id=session_id).count() == 1
    finally:
        generator.close()
