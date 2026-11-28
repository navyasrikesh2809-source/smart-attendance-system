"""Shared isolated database and API fixtures."""

import os
from collections.abc import Generator

os.environ["SECRET_KEY"] = "test-signing-key-not-for-production"
os.environ["EMBEDDING_KEY"] = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["ENVIRONMENT"] = "test"
os.environ["STORE_RAW_IMAGES"] = "false"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.main import create_app


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide an API client backed by a fresh in-memory SQLite database."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def override_db() -> Generator[Session, None, None]:
        """Yield a test session for the overridden database dependency."""
        with factory() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)
    engine.dispose()


def create_auth_header(client: TestClient, role: str = "admin") -> dict[str, str]:
    """Create a test user and return its bearer authorization header."""
    from app.core.database import get_db
    from app.core.security import create_access_token, hash_password
    from app.models import User

    user = User(
        username=f"test-{role}",
        password_hash=hash_password("test-password-123"),
        role=role,
    )
    session_generator = client.app.dependency_overrides[get_db]()
    session = next(session_generator)
    try:
        session.add(user)
        session.commit()
        user_id = user.id
    finally:
        session_generator.close()
    return {"Authorization": f"Bearer {create_access_token(user_id, role)}"}
