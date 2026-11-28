"""Bootstrap the first administrator from environment-provided credentials."""

import logging
import os
import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User

logger = logging.getLogger(__name__)


def main() -> int:
    """Create the initial admin account or return a non-zero status."""
    username = os.environ.get("ADMIN_USERNAME", "").strip()
    password = os.environ.get("ADMIN_PASSWORD", "")
    password_bytes = len(password.encode("utf-8"))
    if not username or not 12 <= password_bytes <= 72:
        logger.error("Set ADMIN_USERNAME and a password between 12 and 72 bytes")
        return 2
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username == username)):
            logger.error("An account with that username already exists")
            return 1
        db.add(
            User(username=username, password_hash=hash_password(password), role="admin")
        )
        db.commit()
    logger.info("Initial administrator account created")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    sys.exit(main())
