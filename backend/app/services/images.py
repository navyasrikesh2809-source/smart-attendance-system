"""In-memory image payload decoding."""

import base64
import binascii


def decode_image_payload(encoded: str, max_bytes: int = 4 * 1024 * 1024) -> bytes:
    """Decode raw base64 or a data URL without writing the image to disk."""
    payload = (
        encoded.split(",", maxsplit=1)[-1] if encoded.startswith("data:") else encoded
    )
    if len(payload) > (max_bytes * 4 // 3) + 4:
        raise ValueError("Image payload exceeds the size limit")
    try:
        decoded = base64.b64decode(payload, validate=True)
    except (binascii.Error, ValueError) as error:
        raise ValueError("Image payload is not valid base64") from error
    if len(decoded) > max_bytes:
        raise ValueError("Image payload exceeds the size limit")
    return decoded
