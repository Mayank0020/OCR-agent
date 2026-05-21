from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
import re

from .config import AgentConfig
from .memory import MemoryRecord


@dataclass
class SummaryEngine:
    config: AgentConfig

    def summarize(self, records: list[MemoryRecord], question: str | None = None) -> str:
        if not records:
            return "No matching screen memory was found yet."

        prompt = build_prompt(records, question)
        ollama_answer = self._try_ollama(prompt)
        if ollama_answer:
            return ollama_answer
        if question and is_current_screen_question(question):
            return current_screen_summary(records[0], records[1:])
        return extractive_summary(records, question)

    def _try_ollama(self, prompt: str) -> str | None:
        try:
            import requests  # type: ignore
        except Exception:
            return None

        try:
            response = requests.post(
                f"{self.config.ollama_url.rstrip('/')}/api/generate",
                json={
                    "model": self.config.ollama_model,
                    "prompt": prompt,
                    "stream": False,
                },
                timeout=20,
            )
            response.raise_for_status()
        except Exception:
            return None

        data = response.json()
        answer = str(data.get("response", "")).strip()
        return answer or None


def build_prompt(records: list[MemoryRecord], question: str | None = None) -> str:
    context_blocks = []
    for record in records[:12]:
        text = record.visible_text[:1800] if record.visible_text else "(no OCR text)"
        context_blocks.append(
            "\n".join(
                [
                    f"Time: {record.timestamp}",
                    f"App: {record.app_name}",
                    f"Window: {record.window_title}",
                    f"Entities: {', '.join(record.entities[:20])}",
                    f"Visible text:\n{text}",
                ]
            )
        )

    task = (
        f"Answer this question using only the screen memory: {question}"
        if question
        else "Summarize what the user was doing from this screen memory."
    )
    return f"{task}\n\nScreen memory:\n\n" + "\n\n---\n\n".join(context_blocks)


def extractive_summary(records: list[MemoryRecord], question: str | None = None) -> str:
    apps = Counter(record.app_name for record in records)
    top_apps = ", ".join(f"{app} ({count})" for app, count in apps.most_common(4))
    lines = [
        f"Found {len(records)} relevant screen memories.",
        f"Most common apps/windows: {top_apps or 'unknown'}.",
    ]
    if question:
        lines.append(f"Question: {question}")

    lines.append("")
    lines.append("Relevant moments:")
    for record in records[:8]:
        snippet = first_useful_snippet(record.visible_text)
        lines.append(f"- {record.timestamp} | {record.app_name} | {record.window_title}")
        if snippet:
            lines.append(f"  {snippet}")
        lines.append(f"  Screenshot: {record.screenshot_path}")
    return "\n".join(lines)


def is_current_screen_question(question: str) -> bool:
    lowered = question.lower()
    return any(
        phrase in lowered
        for phrase in [
            "on my screen",
            "current screen",
            "happening on screen",
            "what is happening",
            "what's happening",
            "what am i looking at",
        ]
    )


def current_screen_summary(current: MemoryRecord, related: list[MemoryRecord]) -> str:
    activity = infer_activity(current)
    snippet = first_useful_snippet(clean_ocr_noise(current.visible_text), max_len=360)
    lines = [
        activity,
        "",
        f"Active app/window: {current.app_name} | {current.window_title}",
    ]
    if snippet:
        lines.extend(["", f"Visible text I could read: {snippet}"])
    if current.entities:
        lines.append(f"Detected items: {', '.join(current.entities[:10])}")
    lines.append(f"Screenshot saved: {current.screenshot_path}")

    if related:
        apps = Counter(record.app_name for record in related[:4])
        related_apps = ", ".join(f"{app} ({count})" for app, count in apps.most_common())
        lines.extend(["", f"I also found recent related context from: {related_apps}."])
    return "\n".join(lines)


def infer_activity(record: MemoryRecord) -> str:
    text = f"{record.window_title}\n{record.visible_text}".lower()
    files = extract_file_names(record.visible_text + "\n" + record.window_title)

    if has_any(text, ["visual studio code", "explorer", "codex", "screen_context_agent", "empty_project"]):
        if files:
            return f"You appear to be working in a code editor on this project, with {files[0]} visible."
        return "You appear to be working in a code editor on the screen context agent project."

    if has_any(text, ["powershell", "command prompt", "screen-agent"]):
        return "You appear to be using a terminal to run the screen context agent."

    if has_any(text, ["chrome", "edge", "firefox", "http", "www."]):
        return "You appear to be viewing a browser page."

    if record.visible_text.strip():
        return "I can see text on the current screen, but the OCR is noisy, so this is my best read."

    return "I captured the current screen, but I could not read useful text from it yet."


def extract_file_names(text: str) -> list[str]:
    matches = re.findall(r"\b[\w.-]+\.(?:py|js|ts|tsx|jsx|md|json|yaml|yml|toml|txt)\b", text)
    seen: set[str] = set()
    files: list[str] = []
    for match in matches:
        if match not in seen:
            files.append(match)
            seen.add(match)
    return files


def has_any(text: str, needles: list[str]) -> bool:
    return any(needle in text for needle in needles)


def clean_ocr_noise(text: str) -> str:
    text = " ".join(text.split())
    text = re.sub(r"[^\w\s:/\\.\-@#()+,|'\"<>]+", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def first_useful_snippet(text: str, max_len: int = 220) -> str:
    clean = " ".join(text.split())
    if len(clean) <= max_len:
        return clean
    return clean[: max_len - 3].rstrip() + "..."
