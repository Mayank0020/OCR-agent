from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AppProfile:
    app_name: str
    category: str
    mode: str
    supports_scroll_memory: bool
    notes: str


def classify_app(app_name: str, window_title: str) -> AppProfile:
    text = f"{app_name} {window_title}".lower()
    if has_any(text, ["vscode", "visual studio code", "code.exe"]):
        return AppProfile(app_name, "code_editor", "coding", True, "VSCode coding assistant mode")
    if has_any(text, ["chrome", "edge", "firefox", "browser"]):
        return AppProfile(app_name, "browser", "reading", True, "Browser reading/research mode")
    if has_any(text, ["slack", "teams", "discord"]):
        return AppProfile(app_name, "chat", "conversation", True, "Chat/context follow-up mode")
    if has_any(text, ["powershell", "terminal", "command prompt", "cmd"]):
        return AppProfile(app_name, "terminal", "coding", False, "Terminal error and command mode")
    if has_any(text, ["zoom", "meet", "webex"]):
        return AppProfile(app_name, "meeting", "meeting", True, "Meeting notes mode")
    if has_any(text, ["pdf", "acrobat", "sumatra"]):
        return AppProfile(app_name, "document", "reading", True, "PDF/document reading mode")
    if "notion" in text:
        return AppProfile(app_name, "notes", "writing", True, "Notes/workspace mode")
    return AppProfile(app_name, "unknown", "general", True, "General screen memory mode")


def has_any(text: str, needles: list[str]) -> bool:
    return any(needle in text for needle in needles)
