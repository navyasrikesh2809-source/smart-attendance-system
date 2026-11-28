"""Input-frame and detected-face quality checks."""

from dataclasses import dataclass


@dataclass(frozen=True)
class QualityResult:
    """Result of evaluating face size, exposure, and sharpness."""

    accepted: bool
    reason: str | None = None


def validate_face_quality(
    frame: object,
    bbox: tuple[int, int, int, int],
    min_face_size: int = 80,
    min_brightness: float = 35,
    max_brightness: float = 220,
    min_sharpness: float = 20,
) -> QualityResult:
    """Reject faces that are too small, poorly lit, or out of focus."""
    x1, y1, x2, y2 = bbox
    height, width = frame.shape[:2]
    if x1 < 0 or y1 < 0 or x2 > width or y2 > height or x2 <= x1 or y2 <= y1:
        return QualityResult(False, "invalid_face_bounds")
    if min(x2 - x1, y2 - y1) < min_face_size:
        return QualityResult(False, "face_too_small")
    import cv2

    crop = frame[y1:y2, x1:x2]
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    brightness = float(gray.mean())
    if not min_brightness <= brightness <= max_brightness:
        return QualityResult(False, "poor_lighting")
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    if sharpness < min_sharpness:
        return QualityResult(False, "image_too_blurry")
    return QualityResult(True)
