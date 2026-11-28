"""People registration, enrollment, and right-to-erasure routes."""

import logging
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.core.config import get_settings
from app.core.database import get_db
from app.ml.recognition import engine
from app.models import AttendanceRecord, FaceEmbedding, Person, User, utc_now
from app.schemas.people import (
    CreatePersonRequest,
    EnrollmentResponse,
    EnrollSamplesRequest,
    PersonResponse,
)
from app.services.audit import record_audit
from app.services.biometrics import encrypt_embedding
from app.services.images import decode_image_payload
from app.services.privacy import remove_retained_images

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/people", tags=["people"])


@router.post("", response_model=PersonResponse, status_code=status.HTTP_201_CREATED)
def create_person(
    payload: CreatePersonRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> Person:
    """Register a person only after explicit biometric consent."""
    if db.scalar(select(Person).where(Person.external_id == payload.external_id)):
        raise HTTPException(status_code=409, detail="Person ID already exists")
    person = Person(
        external_id=payload.external_id,
        full_name=payload.full_name,
        group_name=payload.group_name,
        consent_given=True,
        consent_at=utc_now(),
    )
    db.add(person)
    db.flush()
    record_audit(db, actor.id, "person.created", person.id)
    db.commit()
    db.refresh(person)
    return person


@router.get("", response_model=list[PersonResponse])
def list_people(
    db: Session = Depends(get_db), _: User = Depends(get_current_user)
) -> list[Person]:
    """List people without returning biometric data."""
    return list(db.scalars(select(Person).order_by(Person.full_name)).all())


@router.get("/{person_id}", response_model=PersonResponse)
def get_person(
    person_id: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> Person:
    """Return one person's public profile."""
    person = db.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="Person not found")
    return person


@router.post("/{person_id}/enroll", response_model=EnrollmentResponse)
def enroll_person(
    person_id: str,
    payload: EnrollSamplesRequest,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> EnrollmentResponse:
    """Process 5-10 webcam images in memory and persist encrypted vectors."""
    person = db.get(Person, person_id)
    if person is None or not person.consent_given:
        raise HTTPException(status_code=404, detail="Consenting person not found")
    vectors = [_extract_sample(sample) for sample in payload.samples]
    db.add_all(
        [
            FaceEmbedding(
                person_id=person.id, encrypted_vector=encrypt_embedding(vector)
            )
            for vector in vectors
        ]
    )
    if get_settings().store_raw_images:
        _store_opt_in_images(person.id, payload.samples)
    record_audit(
        db, actor.id, "person.enrolled", person.id, {"samples": str(len(vectors))}
    )
    db.commit()
    return EnrollmentResponse(person_id=person.id, stored_samples=len(vectors))


def _extract_sample(sample: str) -> list[float]:
    """Decode one base64 image and return its face embedding."""
    try:
        image_bytes = decode_image_payload(sample)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    try:
        return engine.extract(image_bytes)
    except ValueError as error:
        logger.warning("Rejected enrollment sample: %s", error)
        raise HTTPException(status_code=422, detail=str(error)) from error


def _store_opt_in_images(person_id: str, samples: list[str]) -> None:
    """Persist raw images only when the explicit environment opt-in is enabled."""
    person_dir = Path("backend") / "data" / "retained_images" / person_id
    person_dir.mkdir(parents=True, exist_ok=True)
    for sample in samples:
        image_bytes = decode_image_payload(sample)
        (person_dir / f"{uuid4()}.jpg").write_bytes(image_bytes)


@router.delete("/{person_id}/biometrics", status_code=status.HTTP_204_NO_CONTENT)
def delete_biometrics(
    person_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> None:
    """Delete all encrypted embeddings for a person."""
    person = db.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="Person not found")
    db.query(FaceEmbedding).filter(FaceEmbedding.person_id == person_id).delete()
    remove_retained_images(person_id)
    record_audit(db, actor.id, "person.biometrics_deleted", person_id)
    db.commit()


@router.delete("/{person_id}", status_code=status.HTTP_204_NO_CONTENT)
def erase_person(
    person_id: str,
    db: Session = Depends(get_db),
    actor: User = Depends(require_admin),
) -> None:
    """Erase a person's biometric and attendance data while retaining an audit event."""
    person = db.get(Person, person_id)
    if person is None:
        raise HTTPException(status_code=404, detail="Person not found")
    db.query(FaceEmbedding).filter(FaceEmbedding.person_id == person_id).delete()
    db.query(AttendanceRecord).filter(AttendanceRecord.person_id == person_id).delete()
    remove_retained_images(person_id)
    record_audit(db, actor.id, "person.erased", person_id)
    db.delete(person)
    db.commit()
