from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path


@dataclass(frozen=True)
class ScreenContext:
    timestamp: datetime
    screenshot_path: Path
    app_name: str
    window_title: str
    visible_text: str
    entities: list[str]
    image_hash: str
    ocr_provider: str
    app_category: str = "unknown"
    mode: str = "general"
    continuity_key: str = ""
    change_type: str = "new_context"
    text_fingerprint: str = ""
    stitched_text: str = ""


def extract_entities(text: str) -> list[str]:
    patterns = [
        r"\b[A-Z][A-Za-z0-9_]{2,}\b",
        r"\b[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+\b",
        r"\b(?:https?://|www\.)\S+\b",
        r"\b[A-Za-z]:\\[^\n\r\t]+\b",
        r"\b[\w.-]+\.(?:py|js|ts|tsx|jsx|md|json|yaml|yml|toml|txt)\b",
    ]
    found: set[str] = set()
    for pattern in patterns:
        found.update(match.group(0).strip(".,;:()[]{}") for match in re.finditer(pattern, text))
    return sorted(entity for entity in found if len(entity) > 2)[:80]
