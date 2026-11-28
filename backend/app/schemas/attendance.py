"""Attendance report schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class AttendanceResponse(BaseModel):
    """Attendance record with non-biometric details."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    session_id: str
    person_id: str
    status: str
    marked_at: datetime
    confidence: float
    liveness_passed: bool
