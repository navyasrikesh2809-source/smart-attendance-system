"""Application lifespan and scheduled absence marking."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime

from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models import AttendanceSession
from app.services.audit import record_audit
from app.services.privacy import purge_expired_data
from app.services.sessions import create_absent_records

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Run a periodic idempotent close-out task with the API process."""
    if get_settings().environment == "test":
        yield
        return
    task = asyncio.create_task(_absence_sweeper())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


async def _absence_sweeper() -> None:
    """Create absent records every minute for sessions that have ended."""
    while True:
        try:
            await asyncio.to_thread(sweep_expired_sessions)
        except (OSError, SQLAlchemyError):
            logger.exception("Could not run scheduled attendance and retention cleanup")
        await asyncio.sleep(60)


def sweep_expired_sessions(now: datetime | None = None) -> int:
    """Close all ended sessions idempotently and return the new absent count."""
    current = now or datetime.now(UTC)
    total = 0
    with SessionLocal() as db:
        sessions = db.scalars(select(AttendanceSession)).all()
        for session in sessions:
            end = session.ends_at
            if end.tzinfo is None:
                end = end.replace(tzinfo=UTC)
            if end <= current:
                absent = create_absent_records(db, session)
                total += absent
                if absent:
                    record_audit(
                        db,
                        None,
                        "session.auto_closed",
                        session.id,
                        {"absent": str(absent)},
                    )
        purge_expired_data(db, current)
        db.commit()
    return total
