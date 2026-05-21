from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from .memory import MemoryRecord


@dataclass(frozen=True)
class ContinuityDecision:
    continuity_key: str
    change_type: str
    text_fingerprint: str
    similarity: float
    stitched_text: str


def analyze_continuity(
    app_name: str,
    window_title: str,
    visible_text: str,
    previous: MemoryRecord | None,
) -> ContinuityDecision:
    fingerprint = text_fingerprint(visible_text)
    key = continuity_key_for(app_name, window_title)
    if previous is None:
        return ContinuityDecision(key, "new_context", fingerprint, 0.0, visible_text)

    similarity = text_similarity(previous.visible_text, visible_text)
    if fingerprint == previous.text_fingerprint:
        change_type = "duplicate_text"
        stitched = previous.stitched_text or previous.visible_text
    elif previous.continuity_key == key and similarity >= 0.72:
        change_type = "scroll_or_minor_change"
        stitched = stitch_text(previous.stitched_text or previous.visible_text, visible_text)
    elif previous.continuity_key == key:
        change_type = "same_app_new_content"
        stitched = visible_text
    else:
        change_type = "new_context"
        stitched = visible_text

    return ContinuityDecision(key, change_type, fingerprint, similarity, stitched)


def continuity_key_for(app_name: str, window_title: str) -> str:
    normalized_title = re.sub(r"\s+", " ", window_title.lower()).strip()
    normalized_title = re.sub(r"\b\d+%|\bpage \d+\b|\bline \d+\b", "", normalized_title)
    base = f"{app_name.lower()}::{normalized_title[:120]}"
    return hashlib.sha1(base.encode("utf-8", errors="ignore")).hexdigest()


def text_fingerprint(text: str) -> str:
    normalized = normalize_for_compare(text)
    return hashlib.sha1(normalized.encode("utf-8", errors="ignore")).hexdigest()


def text_similarity(left: str, right: str) -> float:
    left_norm = normalize_for_compare(left)
    right_norm = normalize_for_compare(right)
    if not left_norm or not right_norm:
        return 0.0
    return SequenceMatcher(None, left_norm[:4000], right_norm[:4000]).ratio()


def stitch_text(previous: str, current: str) -> str:
    previous_lines = useful_lines(previous)
    current_lines = useful_lines(current)
    seen = {line.lower() for line in previous_lines}
    merged = list(previous_lines)
    for line in current_lines:
        if line.lower() not in seen:
            merged.append(line)
            seen.add(line.lower())
    return "\n".join(merged[-220:])


def useful_lines(text: str) -> list[str]:
    lines = [line.strip() for line in text.splitlines()]
    return [line for line in lines if len(line) >= 3]


def normalize_for_compare(text: str) -> str:
    text = text.lower()
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"[^\w\s./:\\-]+", "", text)
    return text.strip()
