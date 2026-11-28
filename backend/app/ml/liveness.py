"""MediaPipe face-mesh measurements and randomized challenge verification."""

import math
import random
from collections.abc import Sequence
from enum import StrEnum


class Challenge(StrEnum):
    """Supported active liveness challenges."""

    BLINK_TWICE = "blink_twice"
    TURN_LEFT = "turn_left"
    TURN_RIGHT = "turn_right"


def eye_aspect_ratio(points: Sequence[tuple[float, float]]) -> float:
    """Calculate eye aspect ratio from six ordered eye landmarks."""
    if len(points) != 6:
        raise ValueError("Eye aspect ratio requires six landmarks")

    def distance(first: int, second: int) -> float:
        """Return the Euclidean distance between two selected landmarks."""
        return math.dist(points[first], points[second])

    horizontal = distance(0, 3)
    if horizontal == 0:
        raise ValueError("Eye landmarks have zero horizontal distance")
    return (distance(1, 5) + distance(2, 4)) / (2 * horizontal)


def choose_challenge() -> Challenge:
    """Select a supported liveness challenge using a cryptographic RNG."""
    return random.SystemRandom().choice(list(Challenge))


class LivenessVerifier:
    """Track blink transitions or head turns for one recognition attempt."""

    def __init__(self, challenge: Challenge | None = None) -> None:
        """Start a challenge chosen randomly unless a test supplies one."""
        self.challenge = challenge or choose_challenge()
        self._eye_closed = False
        self._blinks = 0
        self.passed = False
        self.identity: str | None = None

    def bind_identity(self, identity: str) -> bool:
        """Bind measurements to one match and reset on an identity change."""
        changed = self.identity is not None and self.identity != identity
        if changed:
            self.challenge = choose_challenge()
            self._eye_closed = False
            self._blinks = 0
            self.passed = False
        self.identity = identity
        return changed

    def observe(self, ear: float, yaw: float) -> bool:
        """Consume one face measurement and return whether the challenge passed."""
        if self.passed:
            return True
        if self.challenge == Challenge.BLINK_TWICE:
            self._observe_blink(ear)
        elif self.challenge == Challenge.TURN_LEFT:
            self.passed = yaw < -0.18
        else:
            self.passed = yaw > 0.18
        return self.passed

    def _observe_blink(self, ear: float) -> None:
        """Count a blink only after an eye-close then eye-open transition."""
        if ear < 0.20:
            self._eye_closed = True
        elif ear > 0.24 and self._eye_closed:
            self._blinks += 1
            self._eye_closed = False
            self.passed = self._blinks >= 2


class MediaPipeFaceMesh:
    """Lazy MediaPipe adapter that returns EAR and normalized head yaw."""

    def __init__(self) -> None:
        """Create the tracker on first use to keep API startup lightweight."""
        self._mesh = None

    def measure(self, frame: object) -> tuple[float, float] | None:
        """Measure eye openness and relative nose position from a BGR frame."""
        import cv2
        import mediapipe as mp

        if self._mesh is None:
            self._mesh = mp.solutions.face_mesh.FaceMesh(
                max_num_faces=1, refine_landmarks=True, min_detection_confidence=0.5
            )
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result = self._mesh.process(rgb)
        if not result.multi_face_landmarks:
            return None
        landmarks = result.multi_face_landmarks[0].landmark
        points = [(point.x, point.y) for point in landmarks]
        left = [points[index] for index in (33, 160, 158, 133, 153, 144)]
        right = [points[index] for index in (362, 385, 387, 263, 373, 380)]
        ear = (eye_aspect_ratio(left) + eye_aspect_ratio(right)) / 2
        eye_center = (points[33][0] + points[263][0]) / 2
        eye_width = abs(points[33][0] - points[263][0])
        yaw = (points[1][0] - eye_center) / eye_width if eye_width else 0
        return ear, yaw
