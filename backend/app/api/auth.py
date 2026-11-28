"""Login and account administration routes."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.core.rate_limit import SlidingWindowLimiter
from app.core.security import create_access_token, hash_password, verify_password
from app.models import User
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse
from app.schemas.users import CreateUserRequest

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])
auth_limiter = SlidingWindowLimiter(get_settings().auth_rate_limit)


@router.post("/login", response_model=TokenResponse)
def login(
    credentials: LoginRequest, request: Request, db: Session = Depends(get_db)
) -> TokenResponse:
    """Authenticate a user and return an access token."""
    address = request.client.host if request.client else "unknown"
    if not auth_limiter.allow(address):
        raise HTTPException(status_code=429, detail="Too many login attempts")
    user = db.scalar(select(User).where(User.username == credentials.username))
    if (
        user is None
        or not user.is_active
        or not verify_password(credentials.password, user.password_hash)
    ):
        logger.warning("Rejected login for username %s", credentials.username)
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return TokenResponse(access_token=create_access_token(user.id, user.role))


@router.get("/me", response_model=UserResponse)
def who_am_i(user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's public profile."""
    return user


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: CreateUserRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
) -> User:
    """Create a teacher or administrator account."""
    if db.scalar(select(User).where(User.username == payload.username)):
        raise HTTPException(status_code=409, detail="Username already exists")
    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user
