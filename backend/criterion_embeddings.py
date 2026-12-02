"""Jina embeddings compatible with the precomputed recruitment corpus."""
from unicodedata import normalize

import httpx
import numpy as np

MODEL_NAME = "jina-embeddings-v3"
MODEL_VERSION = f"{MODEL_NAME}:default:1024"
DIMENSIONS = 1024
EMBEDDING_URL = "https://api.jina.ai/v1/embeddings"


def unit_vectors(vectors, count: int) -> np.ndarray:
    matrix = np.asarray(vectors, dtype="<f4")
    if matrix.shape != (count, DIMENSIONS) or not np.isfinite(matrix).all():
        raise ValueError("Vector Jina không đúng số chiều hoặc có giá trị không hợp lệ.")
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    if not np.isfinite(norms).all() or (norms == 0).any():
        raise ValueError("Không chuẩn hóa được vector Jina.")
    return matrix / norms


class CriterionEmbedder:
    def __init__(self, api_key: str, client: httpx.Client):
        self._api_key = api_key
        self._client = client

    def embed(self, texts: list[str], *, query: bool) -> np.ndarray:
        if not self._api_key:
            raise ValueError("Chưa cấu hình JINA_API_KEY.")
        if not texts:
            return np.empty((0, DIMENSIONS), dtype=np.float32)
        # The source index used Jina v3's default task for both texts and queries.
        inputs = [" ".join(normalize("NFC", text).split()) for text in texts]
        response = self._client.post(
            EMBEDDING_URL,
            headers={"Authorization": f"Bearer {self._api_key}"},
            json={"model": MODEL_NAME, "input": inputs},
        )
        response.raise_for_status()
        payload = response.json()
        if payload.get("model") != MODEL_NAME:
            raise ValueError("Jina trả về mô hình khác với chỉ mục.")
        entries = sorted(payload["data"], key=lambda item: item["index"])
        if [entry["index"] for entry in entries] != list(range(len(texts))):
            raise ValueError("Jina trả thiếu hoặc trùng vector.")
        return unit_vectors([entry["embedding"] for entry in entries], len(texts))
