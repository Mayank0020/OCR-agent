from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image


def perceptualish_hash(image: "Image.Image", size: int = 16) -> str:
    """Small grayscale average hash for duplicate detection."""
    thumb = image.convert("L").resize((size, size))
    pixels = list(thumb.getdata())
    avg = sum(pixels) / len(pixels)
    bits = "".join("1" if pixel >= avg else "0" for pixel in pixels)
    return hashlib.sha256(bits.encode("ascii")).hexdigest()
