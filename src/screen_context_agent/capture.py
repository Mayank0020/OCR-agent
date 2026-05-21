from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

if TYPE_CHECKING:
    from PIL import Image


@dataclass(frozen=True)
class CapturedScreen:
    image: "Image.Image"
    timestamp: datetime
    monitor_index: int


class ScreenCaptureEngine:
    """Captures one or more visible monitors."""

    def capture(self, monitor_index: int = 1) -> CapturedScreen:
        from mss import mss
        from PIL import Image

        with mss() as screen:
            monitor = screen.monitors[monitor_index]
            raw = screen.grab(monitor)
            image = Image.frombytes("RGB", raw.size, raw.rgb)
        return CapturedScreen(
            image=image,
            timestamp=datetime.now(timezone.utc),
            monitor_index=monitor_index,
        )

    def capture_all(self) -> Iterable[CapturedScreen]:
        from mss import mss
        from PIL import Image

        with mss() as screen:
            monitors = screen.monitors[1:]
            for index, monitor in enumerate(monitors, start=1):
                raw = screen.grab(monitor)
                image = Image.frombytes("RGB", raw.size, raw.rgb)
                yield CapturedScreen(
                    image=image,
                    timestamp=datetime.now(timezone.utc),
                    monitor_index=index,
                )


def save_capture(capture: CapturedScreen, directory: Path) -> Path:
    stamp = capture.timestamp.strftime("%Y%m%dT%H%M%S%fZ")
    path = directory / f"{stamp}_monitor-{capture.monitor_index}.png"
    capture.image.save(path)
    return path
