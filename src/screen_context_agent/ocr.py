from __future__ import annotations

from dataclasses import dataclass

from PIL import Image
from PIL import ImageFilter, ImageOps


@dataclass(frozen=True)
class OcrResult:
    text: str
    provider: str


class OcrEngine:
    """OCR layer with optional pytesseract support."""

    def __init__(self) -> None:
        try:
            import pytesseract  # type: ignore
        except Exception:
            self._pytesseract = None
        else:
            self._pytesseract = pytesseract

    def extract_text(self, image: Image.Image) -> OcrResult:
        if self._pytesseract is None:
            return OcrResult(
                text="",
                provider="none: install pytesseract and Tesseract OCR for text extraction",
            )

        try:
            prepared = prepare_for_ocr(image)
            text = self._pytesseract.image_to_string(prepared, config="--psm 6")
        except Exception as exc:
            return OcrResult(text="", provider=f"pytesseract-error: {exc}")

        return OcrResult(text=normalize_text(text), provider="pytesseract")


def normalize_text(text: str) -> str:
    lines = [line.strip() for line in text.splitlines()]
    compact = [line for line in lines if line]
    return "\n".join(compact)


def prepare_for_ocr(image: Image.Image) -> Image.Image:
    """Make small UI text easier for Tesseract without changing the saved screenshot."""
    gray = image.convert("L")
    width, height = gray.size
    scaled = gray.resize((width * 2, height * 2))
    contrasted = ImageOps.autocontrast(scaled)
    return contrasted.filter(ImageFilter.SHARPEN)
