"""User administration schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class CreateUserRequest(BaseModel):
    """Validated request to create a user account."""

    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=12, max_length=72)
    role: Literal["admin", "teacher"]

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        """Ensure bcrypt's byte-length limit is not exceeded by Unicode input."""
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class UserSummary(BaseModel):
    """Public user summary."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    role: str
