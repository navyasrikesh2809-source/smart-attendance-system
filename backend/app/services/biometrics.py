"""Encryption and comparison helpers for face embeddings."""

import json
import math

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings


def _cipher() -> Fernet:
    """Create the configured Fernet cipher or report a configuration error."""
    key = get_settings().embedding_key.get_secret_value()
    if not key:
        raise RuntimeError("EMBEDDING_KEY must be configured before storing biometrics")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, UnicodeEncodeError) as error:
        raise RuntimeError("EMBEDDING_KEY must be a valid Fernet key") from error


def encrypt_embedding(vector: list[float]) -> str:
    """Encrypt a numeric embedding for storage."""
    payload = json.dumps(vector, separators=(",", ":"), allow_nan=False).encode("utf-8")
    return _cipher().encrypt(payload).decode("ascii")


def decrypt_embedding(token: str) -> list[float]:
    """Decrypt and validate a stored embedding."""
    try:
        decoded = json.loads(_cipher().decrypt(token.encode("ascii")))
    except (InvalidToken, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Stored embedding cannot be decrypted") from error
    if not isinstance(decoded, list) or not all(
        isinstance(value, (int, float)) for value in decoded
    ):
        raise ValueError("Stored embedding has an invalid format")
    return [float(value) for value in decoded]


def cosine_similarity(left: list[float], right: list[float]) -> float:
    """Compute cosine similarity for two equally sized non-zero vectors."""
    if not left or len(left) != len(right):
        raise ValueError("Embeddings must have equal, non-zero dimensions")
    dot = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if left_norm == 0 or right_norm == 0:
        raise ValueError("Embeddings must not be zero vectors")
    return dot / (left_norm * right_norm)


def match_embedding(
    candidate: list[float], known: dict[str, list[list[float]]], threshold: float
) -> tuple[str | None, float]:
    """Return the best identity only when similarity meets the threshold."""
    if not 0 <= threshold <= 1:
        raise ValueError("Recognition threshold must be between zero and one")
    best_id: str | None = None
    best_score = -1.0
    for person_id, vectors in known.items():
        for vector in vectors:
            score = cosine_similarity(candidate, vector)
            if score > best_score:
                best_id, best_score = person_id, score
    return (best_id, best_score) if best_score >= threshold else (None, best_score)
