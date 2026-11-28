"""Class-session schemas."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CreateSessionRequest(BaseModel):
    """Request to create a scheduled session."""

    course: str = Field(min_length=1, max_length=200)
    group_name: str = Field(min_length=1, max_length=120)
    starts_at: datetime
    ends_at: datetime

    @model_validator(mode="after")
    def validate_time_range(self) -> "CreateSessionRequest":
        """Require timezone-aware timestamps and a positive session duration."""
        if self.starts_at.utcoffset() is None or self.ends_at.utcoffset() is None:
            raise ValueError("starts_at and ends_at must include a timezone")
        if self.ends_at <= self.starts_at:
            raise ValueError("ends_at must be later than starts_at")
        return self


class SessionResponse(BaseModel):
    """Scheduled-session details."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    course: str
    group_name: str
    starts_at: datetime
    ends_at: datetime
