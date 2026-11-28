"""People and enrollment request schemas."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CreatePersonRequest(BaseModel):
    """Consent-bearing registration request."""

    external_id: str = Field(min_length=1, max_length=100)
    full_name: str = Field(min_length=1, max_length=200)
    group_name: str = Field(min_length=1, max_length=120)
    consent_given: Literal[True]


class PersonResponse(BaseModel):
    """Public person details without biometric data."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    external_id: str
    full_name: str
    group_name: str
    consent_given: bool
    consent_at: datetime | None


class EnrollSamplesRequest(BaseModel):
    """Base64 encoded sample images received in memory for enrollment."""

    samples: list[str] = Field(min_length=5, max_length=10)


class EnrollmentResponse(BaseModel):
    """Count of encrypted embeddings created."""

    person_id: str
    stored_samples: int
