from __future__ import annotations

import platform
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class AppContext:
    app_name: str
    window_title: str


def get_active_app_context() -> AppContext:
    if platform.system() == "Windows":
        return _windows_active_window()
    return AppContext(app_name="unknown", window_title="unknown")


def _windows_active_window() -> AppContext:
    command = (
        "Add-Type @'\n"
        "using System;\n"
        "using System.Runtime.InteropServices;\n"
        "using System.Text;\n"
        "public class W {\n"
        "[DllImport(\"user32.dll\")] public static extern IntPtr GetForegroundWindow();\n"
        "[DllImport(\"user32.dll\")] public static extern int GetWindowText(IntPtr hWnd, StringBuilder text, int count);\n"
        "[DllImport(\"user32.dll\")] public static extern uint GetWindowThreadProcessId(IntPtr hWnd, out uint processId);\n"
        "}\n"
        "'@; "
        "$h=[W]::GetForegroundWindow(); "
        "$b=New-Object Text.StringBuilder 1024; "
        "[void][W]::GetWindowText($h,$b,$b.Capacity); "
        "$pidValue=0; "
        "[void][W]::GetWindowThreadProcessId($h,[ref]$pidValue); "
        "$name='unknown'; "
        "try { $name=(Get-Process -Id $pidValue).ProcessName } catch {}; "
        "$name + '|' + $b.ToString()"
    )
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", command],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except Exception:
        return AppContext(app_name="unknown", window_title="unknown")

    output = completed.stdout.strip()
    if "|" in output:
        process_name, title = output.split("|", 1)
    else:
        process_name, title = "unknown", output
    title = title.strip() or "unknown"
    app_name = normalize_process_name(process_name.strip()) or infer_app_name(title)
    return AppContext(app_name=app_name, window_title=title)


def normalize_process_name(process_name: str) -> str:
    known_processes = {
        "code": "VSCode",
        "chrome": "Chrome",
        "msedge": "Edge",
        "firefox": "Firefox",
        "notion": "Notion",
        "slack": "Slack",
        "zoom": "Zoom",
        "windowsterminal": "Terminal",
        "powershell": "PowerShell",
        "cmd": "Command Prompt",
    }
    lowered = process_name.lower()
    return known_processes.get(lowered, process_name or "unknown")


def infer_app_name(window_title: str) -> str:
    lowered = window_title.lower()
    known_apps = {
        "visual studio code": "VSCode",
        "chrome": "Chrome",
        "edge": "Edge",
        "firefox": "Firefox",
        "notion": "Notion",
        "slack": "Slack",
        "zoom": "Zoom",
        "meet": "Google Meet",
        "powershell": "PowerShell",
        "cmd": "Command Prompt",
        "terminal": "Terminal",
    }
    for needle, app in known_apps.items():
        if needle in lowered:
            return app
    if " - " in window_title:
        return window_title.rsplit(" - ", 1)[-1].strip() or "unknown"
    return "unknown"
