"""CPU-compatible InsightFace wrapper with lazy model initialization."""

import logging
from typing import Any

from app.core.config import get_settings
from app.ml.quality import validate_face_quality

logger = logging.getLogger(__name__)


class FaceRecognitionEngine:
    """Detect one face and produce its normalized InsightFace embedding."""

    def __init__(self) -> None:
        """Create an engine without loading the model until it is needed."""
        self._model: Any | None = None

    def _get_model(self) -> Any:
        """Initialize InsightFace on CPU the first time recognition is used."""
        if self._model is None:
            from insightface.app import FaceAnalysis

            self._model = FaceAnalysis(
                name="buffalo_l", providers=["CPUExecutionProvider"]
            )
            self._model.prepare(ctx_id=-1, det_size=(320, 320))
        return self._model

    def extract(self, image_bytes: bytes) -> list[float]:
        """Decode, downscale, validate, and embed one in-memory image."""
        import cv2
        import numpy as np

        image = cv2.imdecode(
            np.frombuffer(image_bytes, dtype=np.uint8), cv2.IMREAD_COLOR
        )
        if image is None:
            raise ValueError("Image payload is not a valid encoded image")
        image = self._downscale(image)
        faces = self._get_model().get(image)
        if len(faces) != 1:
            raise ValueError("Exactly one face must be visible")
        face = faces[0]
        bbox = tuple(int(value) for value in face.bbox)
        quality = validate_face_quality(image, bbox)
        if not quality.accepted:
            raise ValueError(f"Image quality check failed: {quality.reason}")
        vector = np.asarray(face.normed_embedding, dtype=np.float32)
        norm = float(np.linalg.norm(vector))
        if norm == 0:
            raise ValueError("Face model returned an empty embedding")
        return (vector / norm).astype(float).tolist()

    def _downscale(self, image: Any) -> Any:
        """Resize wide frames to the configured width for CPU latency."""
        import cv2

        max_width = get_settings().max_frame_width
        if image.shape[1] <= max_width:
            return image
        ratio = max_width / image.shape[1]
        size = (max_width, int(image.shape[0] * ratio))
        return cv2.resize(image, size, interpolation=cv2.INTER_AREA)


engine = FaceRecognitionEngine()
