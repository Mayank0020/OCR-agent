from __future__ import annotations

import re
from dataclasses import dataclass

from .memory import MemoryRecord
from .summarizer import first_useful_snippet


@dataclass(frozen=True)
class ModeAnswer:
    title: str
    body: str

    def render(self) -> str:
        return f"{self.title}\n\n{self.body}"


def coding_assistant(records: list[MemoryRecord], question: str | None = None) -> ModeAnswer:
    if not records:
        return ModeAnswer("Coding Assistant", "No recent coding context was found.")

    combined = "\n".join(record.visible_text for record in records[:8])
    files = unique_matches(combined, r"\b[\w.-]+\.(?:py|js|ts|tsx|jsx|md|json|yaml|yml|toml|txt)\b")
    errors = extract_error_lines(combined)
    diagnostics = extract_diagnostic_lines(combined)
    current = records[0]

    lines = [f"Current context: {current.app_name} | {current.window_title}"]
    if question:
        lines.append(f"Question: {question}")
    if files:
        lines.append(f"Visible files: {', '.join(files[:8])}")

    if diagnostics:
        lines.append("")
        lines.append("Likely diagnostic:")
        lines.extend(f"- {line}" for line in diagnostics[:8])
        explanation = explain_python_or_pylance_issue("\n".join(diagnostics))
        if explanation:
            lines.extend(["", "What it probably means:", explanation])
    elif errors:
        lines.append("")
        lines.append("Likely errors or warnings:")
        lines.extend(f"- {line}" for line in errors[:8])
    else:
        lines.append("")
        lines.append("I do not see a clear error message in recent OCR text.")

    snippet = first_useful_snippet(combined, max_len=500)
    if snippet:
        lines.extend(["", f"Recent code/text: {snippet}"])

    lines.extend(
        [
            "",
            "Suggested next step: keep the error tooltip or terminal error visible, then run `screen-agent code --question \"explain this error\" --delay 3`.",
        ]
    )
    return ModeAnswer("Coding Assistant", "\n".join(lines))


def meeting_assistant(records: list[MemoryRecord]) -> ModeAnswer:
    meeting_records = [
        record
        for record in records
        if any(word in f"{record.app_name} {record.window_title}".lower() for word in ["zoom", "meet", "teams"])
    ]
    target = meeting_records or records
    if not target:
        return ModeAnswer(
            "Meeting Mode",
            "No recent Zoom, Meet, or Teams context was found. Start capture during a meeting, then run this again.",
        )

    combined = "\n".join(record.visible_text for record in target[:12])
    action_items = extract_action_items(combined)
    lines = [
        f"Meeting context records: {len(target)}",
        f"Most recent window: {target[0].app_name} | {target[0].window_title}",
        "",
        "Summary:",
        first_useful_snippet(combined, max_len=600) or "No readable meeting text was captured yet.",
    ]
    if action_items:
        lines.extend(["", "Possible action items:"])
        lines.extend(f"- {item}" for item in action_items[:10])
    else:
        lines.extend(["", "Possible action items: none detected from OCR text yet."])
    return ModeAnswer("Meeting Mode", "\n".join(lines))


def workflow_agent(records: list[MemoryRecord], goal: str) -> ModeAnswer:
    if not records:
        return ModeAnswer("Workflow Agent", "I could not find matching memory for that workflow request.")

    files = unique_matches(
        "\n".join(record.visible_text + "\n" + record.window_title for record in records),
        r"\b[\w.-]*(?:ppo|config)[\w.-]*\.(?:py|json|yaml|yml|toml|txt)\b",
    )
    target = records[0]
    lines = [
        f"Goal: {goal}",
        f"Best memory: {target.timestamp} | {target.app_name} | {target.window_title}",
        f"Screenshot: {target.screenshot_path}",
    ]
    if files:
        lines.append(f"Likely file to open: {files[0]}")
    else:
        lines.append("I found related context, but not a concrete file name yet.")
    lines.append("Autonomous opening is staged as a next step; for safety this command reports the target first.")
    return ModeAnswer("Workflow Agent", "\n".join(lines))


def voice_answer(text: str) -> ModeAnswer:
    return ModeAnswer("Voice Interaction", text)


def extract_error_lines(text: str) -> list[str]:
    lines = [line.strip() for line in text.splitlines()]
    needles = ["error", "exception", "traceback", "failed", "warning", "modulenotfound", "assertionerror"]
    return [line for line in lines if any(needle in line.lower() for needle in needles)]


def extract_diagnostic_lines(text: str) -> list[str]:
    lines = [line.strip() for line in text.splitlines()]
    needles = [
        "pylance",
        "reportundefinedvariable",
        "not defined",
        "statements must be separated",
        "syntaxerror",
        "nameerror",
        "undefined",
    ]
    return [line for line in lines if any(needle in line.lower() for needle in needles)]


def explain_python_or_pylance_issue(text: str) -> str:
    lowered = text.lower()
    if "statements must be separated" in lowered:
        return (
            "Pylance thinks there is invalid Python syntax near the highlighted code. "
            "In your screenshot, there appears to be extra text after an expression on the same line. "
            "Remove that stray token, or put a valid statement on a new line."
        )
    if "not defined" in lowered or "reportundefinedvariable" in lowered:
        return (
            "A name is being used before Python/Pylance can find a definition for it. "
            "Either define the variable, import it, or remove the accidental text if it was typed by mistake."
        )
    if "syntaxerror" in lowered:
        return "Python cannot parse the line. Check for stray characters, missing commas, missing parentheses, or text accidentally inserted into code."
    if "nameerror" in lowered:
        return "Python reached a variable or function name that does not exist in the current scope."
    return ""


def extract_action_items(text: str) -> list[str]:
    lines = [line.strip(" -\t") for line in text.splitlines()]
    needles = ["todo", "action", "follow up", "follow-up", "next step", "owner", "due"]
    return [line for line in lines if any(needle in line.lower() for needle in needles) and len(line) > 4]


def unique_matches(text: str, pattern: str) -> list[str]:
    seen: set[str] = set()
    values: list[str] = []
    for match in re.findall(pattern, text, flags=re.IGNORECASE):
        if match not in seen:
            values.append(match)
            seen.add(match)
    return values
