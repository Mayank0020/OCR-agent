from screen_context_agent.context import extract_entities
from screen_context_agent.ocr import normalize_text
from screen_context_agent.summarizer import first_useful_snippet


def test_normalize_text_removes_empty_lines() -> None:
    assert normalize_text(" hello \n\n world ") == "hello\nworld"


def test_extract_entities_finds_files_and_urls() -> None:
    entities = extract_entities("Open train_ppo.py and https://example.com/PPO")
    assert "train_ppo.py" in entities
    assert "https://example.com/PPO" in entities


def test_first_useful_snippet_limits_length() -> None:
    snippet = first_useful_snippet("x " * 200, max_len=20)
    assert len(snippet) <= 20
    assert snippet.endswith("...")
