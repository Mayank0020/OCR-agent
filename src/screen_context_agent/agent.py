from __future__ import annotations

import time
from dataclasses import dataclass

from .app_context import get_active_app_context
from .capture import ScreenCaptureEngine, save_capture
from .config import AgentConfig
from .context import ScreenContext, extract_entities
from .embeddings import EmbeddingEngine
from .hashing import perceptualish_hash
from .memory import MemoryRecord, MemoryStore
from .ocr import OcrEngine
from .summarizer import SummaryEngine


@dataclass
class CaptureResult:
    saved: bool
    message: str
    memory_id: int | None = None


class ScreenContextAgent:
    def __init__(self, config: AgentConfig | None = None) -> None:
        self.config = config or AgentConfig.load()
        self.config.ensure_dirs()
        self.capture_engine = ScreenCaptureEngine()
        self.ocr_engine = OcrEngine()
        self.embedding_engine = EmbeddingEngine(enabled=self.config.enable_embeddings)
        self.memory = MemoryStore(self.config.database_path)
        self.summarizer = SummaryEngine(self.config)

    def capture_once(
        self,
        monitor: int = 1,
        skip_duplicates: bool = True,
        delay: float = 0.0,
    ) -> CaptureResult:
        if delay > 0:
            time.sleep(delay)
        try:
            capture = self.capture_engine.capture(monitor)
        except ModuleNotFoundError as exc:
            return CaptureResult(
                saved=False,
                message=(
                    f"Missing capture dependency: {exc.name}. "
                    "Run `pip install -e .` or install the package dependencies."
                ),
            )
        image_hash = perceptualish_hash(capture.image)

        if skip_duplicates and image_hash in self.memory.recent_hashes(self.config.duplicate_hash_window):
            return CaptureResult(saved=False, message="Skipped duplicate-looking screen.")

        screenshot_path = save_capture(capture, self.config.screenshots_dir)
        ocr = self.ocr_engine.extract_text(capture.image)
        app = get_active_app_context()
        visible_text = ocr.text
        context = ScreenContext(
            timestamp=capture.timestamp,
            screenshot_path=screenshot_path,
            app_name=app.app_name,
            window_title=app.window_title,
            visible_text=visible_text,
            entities=extract_entities(visible_text + "\n" + app.window_title),
            image_hash=image_hash,
            ocr_provider=ocr.provider,
        )
        embedding = self.embedding_engine.encode(
            "\n".join([context.app_name, context.window_title, context.visible_text])
        )
        memory_id = self.memory.add(context, embedding)
        return CaptureResult(
            saved=True,
            memory_id=memory_id,
            message=f"Saved memory #{memory_id} using OCR provider: {ocr.provider}",
        )

    def capture_loop(self, interval: float = 5.0, monitor: int = 1) -> None:
        while True:
            result = self.capture_once(monitor=monitor)
            print(result.message, flush=True)
            time.sleep(interval)

    def search(self, query: str, limit: int = 8) -> list[MemoryRecord]:
        records: list[MemoryRecord] = []
        query_embedding = self.embedding_engine.encode(query)
        if query_embedding is not None:
            records.extend(self.memory.search_semantic(query_embedding, limit=limit))

        try:
            text_records = self.memory.search_text(escape_fts_query(query), limit=limit)
        except Exception:
            text_records = []

        seen = {record.id for record in records}
        for record in text_records:
            if record.id not in seen:
                records.append(record)
                seen.add(record.id)
        return records[:limit]

    def summarize_recent(self, minutes: int = 30) -> str:
        return self.summarizer.summarize(self.memory.recent(minutes=minutes))

    def ask(
        self,
        question: str,
        limit: int = 8,
        capture_current: bool = True,
        delay: float = 0.0,
    ) -> str:
        records: list[MemoryRecord] = []
        if capture_current:
            capture_result = self.capture_once(skip_duplicates=False, delay=delay)
            if capture_result.memory_id is not None:
                current = self.memory.get(capture_result.memory_id)
                if current is not None:
                    records.append(current)

        seen = {record.id for record in records}
        for record in self.search(question, limit=limit):
            if record.id not in seen:
                records.append(record)
                seen.add(record.id)

        if capture_current and len(records) < limit:
            for record in self.memory.recent(minutes=10, limit=limit):
                if record.id not in seen:
                    records.append(record)
                    seen.add(record.id)
                if len(records) >= limit:
                    break

        return self.summarizer.summarize(records[:limit], question=question)


def escape_fts_query(query: str) -> str:
    tokens = [token.replace('"', "") for token in query.split() if token.strip()]
    if not tokens:
        return '""'
    return " OR ".join(f'"{token}"' for token in tokens)
