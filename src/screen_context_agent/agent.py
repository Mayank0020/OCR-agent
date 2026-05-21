from __future__ import annotations

import time
from dataclasses import dataclass

from .app_context import get_active_app_context
from .app_awareness import classify_app
from .capture import ScreenCaptureEngine, save_capture
from .config import AgentConfig
from .continuity import analyze_continuity
from .context import ScreenContext, extract_entities
from .embeddings import EmbeddingEngine
from .hashing import perceptualish_hash
from .memory import MemoryRecord, MemoryStore
from .modes import coding_assistant, meeting_assistant, voice_answer, workflow_agent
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
        app_profile = classify_app(app.app_name, app.window_title)
        visible_text = ocr.text
        previous = self.memory.latest_for_app(app.app_name, app.window_title)
        continuity = analyze_continuity(app.app_name, app.window_title, visible_text, previous)
        context = ScreenContext(
            timestamp=capture.timestamp,
            screenshot_path=screenshot_path,
            app_name=app.app_name,
            window_title=app.window_title,
            visible_text=visible_text,
            entities=extract_entities(visible_text + "\n" + app.window_title),
            image_hash=image_hash,
            ocr_provider=ocr.provider,
            app_category=app_profile.category,
            mode=app_profile.mode,
            continuity_key=continuity.continuity_key,
            change_type=continuity.change_type,
            text_fingerprint=continuity.text_fingerprint,
            stitched_text=continuity.stitched_text,
        )
        embedding = self.embedding_engine.encode(
            "\n".join([context.app_name, context.window_title, context.visible_text])
        )
        memory_id = self.memory.add(context, embedding)
        return CaptureResult(
            saved=True,
            memory_id=memory_id,
            message=(
                f"Saved memory #{memory_id} | app={app_profile.app_name} "
                f"| mode={app_profile.mode} | change={continuity.change_type} "
                f"| OCR={ocr.provider}"
            ),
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

    def timeline(self, minutes: int = 60, limit: int = 20) -> str:
        records = self.memory.recent(minutes=minutes, limit=limit)
        if not records:
            return "No recent screen memory was found."
        lines = [f"Recent timeline ({len(records)} records):"]
        for record in records:
            lines.append(
                f"- {record.timestamp} | {record.app_name} | {record.mode} | "
                f"{record.change_type} | {record.window_title}"
            )
        return "\n".join(lines)

    def latest(self) -> str:
        record = self.memory.latest()
        if record is None:
            return "No screen memories have been captured yet."
        snippet = record.visible_text[:1200].strip() or "(no OCR text)"
        return "\n".join(
            [
                f"Latest memory #{record.id}",
                f"Time: {record.timestamp}",
                f"App: {record.app_name}",
                f"Mode: {record.mode}",
                f"Change: {record.change_type}",
                f"Window: {record.window_title}",
                f"Screenshot: {record.screenshot_path}",
                "",
                "OCR text:",
                snippet,
            ]
        )

    def code_mode(
        self,
        question: str | None = None,
        minutes: int = 60,
        capture_current: bool = True,
        delay: float = 0.0,
    ) -> str:
        fresh: list[MemoryRecord] = []
        if capture_current:
            capture_result = self.capture_once(skip_duplicates=False, delay=delay)
            if capture_result.memory_id is not None:
                current = self.memory.get(capture_result.memory_id)
                if current is not None:
                    fresh.append(current)

        records = self.memory.recent_by_mode("coding", minutes=minutes, limit=30)
        if not records:
            records = [
                record
                for record in self.memory.recent(minutes=minutes, limit=50)
                if any(
                    word in f"{record.app_name} {record.window_title} {record.visible_text}".lower()
                    for word in ["vscode", "visual studio code", "terminal", "powershell", ".py", "traceback", "error"]
                )
            ][:30]

        seen = {record.id for record in fresh}
        ordered = fresh + [record for record in records if record.id not in seen]
        return coding_assistant(ordered, question=question).render()

    def meeting_mode(self, minutes: int = 90) -> str:
        records = self.memory.recent_by_mode("meeting", minutes=minutes, limit=40)
        if not records:
            records = [
                record
                for record in self.memory.recent(minutes=minutes, limit=60)
                if any(
                    word in f"{record.app_name} {record.window_title}".lower()
                    for word in ["zoom", "meet", "teams"]
                )
            ][:40]
        return meeting_assistant(records).render()

    def voice_mode(self, minutes: int = 20) -> str:
        try:
            import speech_recognition as sr  # type: ignore
        except Exception:
            return voice_answer(
                "Voice support needs the optional `speech_recognition` package and a microphone backend. "
                "Install it, then rerun `screen-agent voice`."
            ).render()

        recognizer = sr.Recognizer()
        with sr.Microphone() as source:
            print("Listening...", flush=True)
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=8)
        try:
            question = recognizer.recognize_google(audio)
        except Exception as exc:
            return voice_answer(f"I could not understand the voice request: {exc}").render()
        return self.ask(question, capture_current=False, limit=8)

    def workflow(self, goal: str, limit: int = 8) -> str:
        records = self.search(goal, limit=limit)
        return workflow_agent(records, goal).render()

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
