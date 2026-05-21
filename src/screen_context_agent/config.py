from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AgentConfig:
    home: Path
    screenshots_dir: Path
    database_path: Path
    ollama_url: str
    ollama_model: str
    enable_embeddings: bool
    duplicate_hash_window: int = 8

    @classmethod
    def load(cls) -> "AgentConfig":
        home = Path(os.getenv("SCREEN_AGENT_HOME", str(Path.home() / ".screen_agent"))).resolve()
        screenshots_dir = home / "screenshots"
        return cls(
            home=home,
            screenshots_dir=screenshots_dir,
            database_path=home / "memory.sqlite3",
            ollama_url=os.getenv("OLLAMA_URL", "http://localhost:11434"),
            ollama_model=os.getenv("OLLAMA_MODEL", "llama3.1"),
            enable_embeddings=os.getenv("SCREEN_AGENT_ENABLE_EMBEDDINGS", "0").lower()
            in {"1", "true", "yes", "on"},
        )

    def ensure_dirs(self) -> None:
        self.home.mkdir(parents=True, exist_ok=True)
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
