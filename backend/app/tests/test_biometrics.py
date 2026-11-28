"""Tests for encrypted embeddings, matching, and active liveness logic."""

import pytest

from app.ml.liveness import (
    Challenge,
    LivenessVerifier,
    choose_challenge,
    eye_aspect_ratio,
)
from app.services.biometrics import (
    cosine_similarity,
    decrypt_embedding,
    encrypt_embedding,
    match_embedding,
)


def test_embedding_encryption_round_trip_and_tamper_rejection() -> None:
    """Encrypted vectors round-trip and tampering is rejected."""
    token = encrypt_embedding([0.1, 0.2, 0.3])
    assert decrypt_embedding(token) == [0.1, 0.2, 0.3]
    with pytest.raises(ValueError):
        decrypt_embedding(token[:-2] + "xx")


def test_embedding_encryption_requires_a_fernet_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing or malformed encryption keys fail explicitly."""
    from types import SimpleNamespace

    from pydantic import SecretStr

    monkeypatch.setattr(
        "app.services.biometrics.get_settings",
        lambda: SimpleNamespace(embedding_key=SecretStr("")),
    )
    with pytest.raises(RuntimeError, match="EMBEDDING_KEY"):
        encrypt_embedding([0.1])
    monkeypatch.setattr(
        "app.services.biometrics.get_settings",
        lambda: SimpleNamespace(embedding_key=SecretStr("bad")),
    )
    with pytest.raises(RuntimeError, match="Fernet"):
        encrypt_embedding([0.1])


def test_cosine_similarity_validates_inputs() -> None:
    """Cosine similarity handles normalized vectors and rejects invalid dimensions."""
    assert cosine_similarity([1.0, 0.0], [1.0, 0.0]) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        cosine_similarity([1.0], [1.0, 2.0])
    with pytest.raises(ValueError):
        cosine_similarity([0.0], [1.0])


def test_match_embedding_applies_threshold() -> None:
    """Only matches that meet the threshold return a person identifier."""
    known = {"person-1": [[1.0, 0.0]], "person-2": [[0.0, 1.0]]}
    assert match_embedding([1.0, 0.0], known, 0.8) == ("person-1", 1.0)
    assert match_embedding([-1.0, 0.0], known, 0.8) == (None, 0.0)
    with pytest.raises(ValueError):
        match_embedding([1.0], known, 1.1)


def test_liveness_challenge_requires_two_complete_blinks() -> None:
    """Blink challenge counts close-open transitions and requires two."""
    verifier = LivenessVerifier(Challenge.BLINK_TWICE)
    assert not verifier.observe(0.1, 0)
    assert not verifier.observe(0.3, 0)
    assert not verifier.observe(0.1, 0)
    assert verifier.observe(0.3, 0)


@pytest.mark.parametrize(
    ("challenge", "yaw", "expected"),
    [(Challenge.TURN_LEFT, -0.2, True), (Challenge.TURN_RIGHT, 0.2, True)],
)
def test_liveness_turn_challenges(
    challenge: Challenge, yaw: float, expected: bool
) -> None:
    """Head-turn challenges pass only when yaw crosses the required side."""
    assert LivenessVerifier(challenge).observe(0.3, yaw) is expected


def test_liveness_progress_is_bound_to_one_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Changing recognized identity resets the prior challenge state."""
    monkeypatch.setattr(
        "app.ml.liveness.choose_challenge", lambda: Challenge.TURN_RIGHT
    )
    verifier = LivenessVerifier(Challenge.TURN_LEFT)
    assert not verifier.bind_identity("person-a")
    assert verifier.observe(0.3, -0.25)
    assert verifier.bind_identity("person-b")
    assert not verifier.passed
    assert not verifier.observe(0.3, -0.25)


def test_liveness_verifier_does_not_pass_wrong_turn() -> None:
    """A head turn toward the opposite direction does not satisfy the prompt."""
    assert not LivenessVerifier(Challenge.TURN_LEFT).observe(0.3, 0.25)
    assert not LivenessVerifier(Challenge.TURN_RIGHT).observe(0.3, -0.25)


def test_eye_aspect_ratio_validates_and_measures_landmarks() -> None:
    """Eye aspect ratio rejects malformed landmarks and computes valid ratios."""
    points = [(0, 0), (1, 1), (2, 1), (4, 0), (2, -1), (1, -1)]
    assert eye_aspect_ratio(points) == pytest.approx(0.5)
    with pytest.raises(ValueError):
        eye_aspect_ratio(points[:5])


def test_random_challenge_uses_supported_challenge() -> None:
    """Random selection always yields one of the known user challenges."""
    assert choose_challenge() in set(Challenge)
