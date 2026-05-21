from __future__ import annotations

from dataclasses import dataclass


@dataclass
class EmbeddingEngine:
    model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    enabled: bool = False

    def __post_init__(self) -> None:
        self._model = None
        if not self.enabled:
            return
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
        except Exception:
            self._model = None
        else:
            self._model = SentenceTransformer(self.model_name)

    @property
    def available(self) -> bool:
        return self._model is not None

    def encode(self, text: str) -> list[float] | None:
        if not self._model or not text.strip():
            return None
        import numpy as np

        vector = self._model.encode([text], normalize_embeddings=True)[0]
        return np.asarray(vector, dtype=np.float32).tolist()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    import numpy as np

    a = np.asarray(left, dtype=np.float32)
    b = np.asarray(right, dtype=np.float32)
    denom = float(np.linalg.norm(a) * np.linalg.norm(b))
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)
