"""Authenticated websocket endpoint for liveness-gated recognition."""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import decode_access_token
from app.ml.liveness import LivenessVerifier, MediaPipeFaceMesh, choose_challenge
from app.ml.recognition import engine
from app.models import AttendanceSession, Person, User
from app.services.attendance import load_known_embeddings, mark_present
from app.services.biometrics import match_embedding
from app.services.images import decode_image_payload

logger = logging.getLogger(__name__)
router = APIRouter(tags=["recognition"])
recognition_limiter = SlidingWindowLimiter(get_settings().recognition_rate_limit)
face_mesh = MediaPipeFaceMesh()


@router.websocket("/ws/recognize")
async def recognize(websocket: WebSocket, db: Session = Depends(get_db)) -> None:
    """Authenticate a webcam stream and mark attendance only after liveness."""
    address = websocket.client.host if websocket.client else "unknown"
    await websocket.accept()
    if not recognition_limiter.allow(address):
        await websocket.close(code=4429, reason="Recognition rate limit exceeded")
        return
    identity = await _authenticate_stream(websocket, db)
    if identity is None:
        return
    user, session = identity
    known = load_known_embeddings(db, session.group_name)
    challenge = choose_challenge()
    verifier = LivenessVerifier(challenge)
    await websocket.send_json({"type": "challenge", "challenge": challenge.value})
    await _stream_frames(websocket, db, session, user, known, verifier, address)


async def _authenticate_stream(
    websocket: WebSocket, db: Session
) -> tuple[User, AttendanceSession] | None:
    """Authenticate the initial stream message and resolve its session."""
    try:
        initial = await asyncio.wait_for(websocket.receive_json(), timeout=10)
    except TimeoutError:
        await websocket.close(code=4401, reason="Authentication timed out")
        return None
    except (ValueError, WebSocketDisconnect):
        await websocket.close(code=4401, reason="Invalid authentication message")
        return None
    if not isinstance(initial, dict):
        await websocket.close(code=4401, reason="Invalid authentication message")
        return None
    payload = decode_access_token(str(initial.get("token", "")))
    user = db.get(User, payload["sub"]) if payload else None
    session = db.get(AttendanceSession, str(initial.get("session_id", "")))
    if user is None or not user.is_active or session is None:
        await websocket.close(code=4401, reason="Authentication or session invalid")
        return None
    now = datetime.now(UTC)
    if not _is_session_open(session, now):
        await websocket.close(code=4409, reason="Session is not active")
        return None
    return user, session


async def _stream_frames(
    websocket: WebSocket,
    db: Session,
    session: AttendanceSession,
    user: User,
    known: dict[str, list[list[float]]],
    verifier: LivenessVerifier,
    address: str,
) -> None:
    """Process rate-limited frames, skipping configured frames for CPU capacity."""
    frames = 0
    while True:
        try:
            message = await websocket.receive_json()
        except WebSocketDisconnect:
            return
        frames += 1
        if not isinstance(message, dict):
            await websocket.send_json(
                {"type": "error", "detail": "Frame must be an object"}
            )
            continue
        if not recognition_limiter.allow(address):
            await websocket.close(code=4429, reason="Recognition rate limit exceeded")
            return
        if frames % (get_settings().frame_skip + 1):
            continue
        response = _process_frame(message, db, session, user, known, verifier)
        await websocket.send_json(response)


def _process_frame(
    message: dict[str, Any],
    db: Session,
    session: AttendanceSession,
    user: User,
    known: dict[str, list[list[float]]],
    verifier: LivenessVerifier,
) -> dict[str, object]:
    """Recognize one image and record attendance after the challenge succeeds."""
    try:
        image_bytes = decode_image_payload(str(message.get("frame", "")))
        embedding = engine.extract(image_bytes)
    except ImportError:
        logger.exception("Face recognition dependencies are not installed")
        return {"type": "error", "detail": "Face recognition service is unavailable"}
    except (ValueError, TypeError) as error:
        logger.warning("Rejected recognition frame: %s", error)
        return {"type": "error", "detail": str(error)}
    person_id, score = match_embedding(
        embedding, known, get_settings().recognition_threshold
    )
    if person_id is None:
        return {
            "type": "recognition",
            "person": "unknown",
            "confidence": round(score, 4),
        }
    if verifier.bind_identity(person_id):
        return {
            "type": "liveness",
            "person_id": person_id,
            "challenge": verifier.challenge.value,
            "passed": False,
        }
    try:
        measurement = _measure_liveness(image_bytes)
    except ImportError:
        logger.exception("Liveness dependencies are not installed")
        return {"type": "error", "detail": "Liveness service is unavailable"}
    if measurement is None:
        return {"type": "liveness", "person_id": person_id, "passed": False}
    passed = verifier.observe(*measurement)
    if not passed:
        return {"type": "liveness", "person_id": person_id, "passed": False}
    person = db.get(Person, person_id)
    if person is None:
        return {
            "type": "recognition",
            "person": "unknown",
            "confidence": round(score, 4),
        }
    record, created = mark_present(db, session, person, score)
    return {
        "type": "attendance",
        "person_id": person_id,
        "name": person.full_name,
        "status": record.status,
        "confidence": round(score, 4),
        "liveness_passed": record.liveness_passed,
        "created": created,
        "actor_id": user.id,
    }


def _measure_liveness(image_bytes: bytes) -> tuple[float, float] | None:
    """Decode an image in memory and extract MediaPipe eye/head measurements."""
    import cv2
    import numpy as np

    frame = cv2.imdecode(np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
    return face_mesh.measure(frame) if frame is not None else None


def _is_session_open(session: AttendanceSession, now: datetime) -> bool:
    """Check that the current UTC time falls within the session bounds."""
    starts = session.starts_at
    ends = session.ends_at
    if starts.tzinfo is None:
        starts = starts.replace(tzinfo=UTC)
    if ends.tzinfo is None:
        ends = ends.replace(tzinfo=UTC)
    return starts <= now <= ends
