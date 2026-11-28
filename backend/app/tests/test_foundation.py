"""Foundation endpoint and core-helper tests."""

from fastapi.testclient import TestClient

from app.api.auth import auth_limiter
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import decode_access_token, hash_password, verify_password
from app.models import User
from app.tests.conftest import create_auth_header


def test_health_endpoint(client: TestClient) -> None:
    """Health endpoint reports that the API is responsive."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_login_and_me_endpoints(client: TestClient) -> None:
    """Login issues a bearer token accepted by the user profile endpoint."""
    from app.core.database import get_db

    session_generator = client.app.dependency_overrides[get_db]()
    session = next(session_generator)
    try:
        session.add(
            User(
                username="teacher",
                password_hash=hash_password("correct-password"),
                role="teacher",
            )
        )
        session.commit()
    finally:
        session_generator.close()
    login_response = client.post(
        "/api/v1/auth/login",
        json={"username": "teacher", "password": "correct-password"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]
    profile = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert profile.status_code == 200
    assert profile.json()["username"] == "teacher"


def test_login_rejects_bad_credentials(client: TestClient) -> None:
    """Login rejects an unknown username without issuing a token."""
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "missing", "password": "incorrect-password"},
    )
    assert response.status_code == 401


def test_create_user_requires_admin_and_validates_role(client: TestClient) -> None:
    """Account creation is protected and accepts supported roles only."""
    denied = client.post(
        "/api/v1/auth/users",
        json={"username": "new", "password": "long-password-123", "role": "teacher"},
    )
    assert denied.status_code == 401
    headers = create_auth_header(client)
    created = client.post(
        "/api/v1/auth/users",
        json={"username": "new", "password": "long-password-123", "role": "teacher"},
        headers=headers,
    )
    assert created.status_code == 201
    invalid = client.post(
        "/api/v1/auth/users",
        json={"username": "other", "password": "long-password-123", "role": "student"},
        headers=headers,
    )
    assert invalid.status_code == 422
    unicode_password = client.post(
        "/api/v1/auth/users",
        json={"username": "wide", "password": "é" * 40, "role": "teacher"},
        headers=headers,
    )
    assert unicode_password.status_code == 422


def test_password_hash_and_token_round_trip() -> None:
    """Password hashes and signed tokens round-trip without exposing credentials."""
    password_hash = hash_password("strong-password")
    assert password_hash != "strong-password"
    assert verify_password("strong-password", password_hash)
    assert not verify_password("wrong-password", password_hash)
    assert not verify_password("é" * 40, password_hash)
    assert decode_access_token("invalid") is None


def test_sliding_window_limiter_expires_old_events() -> None:
    """Limiter admits calls again after the oldest event leaves the window."""
    limiter = SlidingWindowLimiter(limit=2, window_seconds=10)
    assert limiter.allow("client", now=1)
    assert limiter.allow("client", now=2)
    assert not limiter.allow("client", now=3)
    assert limiter.allow("client", now=12)


def test_auth_endpoint_rate_limit(client: TestClient) -> None:
    """Login endpoint returns HTTP 429 after the configured limit."""
    previous_limit = auth_limiter.limit
    auth_limiter.limit = 0
    try:
        response = client.post(
            "/api/v1/auth/login",
            json={"username": "none", "password": "not-a-real-password"},
        )
        assert response.status_code == 429
    finally:
        auth_limiter.limit = previous_limit
