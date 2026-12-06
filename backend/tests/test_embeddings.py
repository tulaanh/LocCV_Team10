import asyncio
import json

import httpx
import pytest

from backend.config import Settings
from backend.embeddings import EmbeddingFailure, cosine_similarity, embed_text, job_text


def test_cosine_similarity():
    assert cosine_similarity([1, 0], [1, 0]) == 1
    assert cosine_similarity([1, 0], [0, 1]) == 0


def test_job_text_contains_matching_fields():
    class Job:
        title = "React developer"
        description = ["Build frontend"]
        requirements = ["Testing"]
        skills = ["React"]
        experience = "Two years"

    text = job_text(Job())
    assert "React developer" in text
    assert "Testing" in text


def test_embed_text_uses_jina_with_expected_payload():
    requests = []
    vector = [0.25] + [0.0] * 1023

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append((str(request.url), request.headers.get("Authorization"), json.loads(request.content)))
        return httpx.Response(200, json={"model": "jina-embeddings-v3", "data": [{"index": 0, "embedding": vector}]})

    settings = Settings(embedding_api_key="", jina_api_key="jina-test-key", gemini_api_key="gemini-key")

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            doc_vec = await embed_text(settings, "  Backend   Python  ", "RETRIEVAL_DOCUMENT", client=client)
            query_vec = await embed_text(settings, "Python JD", "RETRIEVAL_QUERY", client=client)
            return doc_vec, query_vec

    doc_vec, query_vec = asyncio.run(run())
    assert len(doc_vec) == 1024
    assert len(query_vec) == 1024
    assert requests[0][0] == "https://api.jina.ai/v1/embeddings"
    assert requests[0][1] == "Bearer jina-test-key"
    assert requests[0][2] == {
        "model": "jina-embeddings-v3",
        "task": "retrieval.passage",
        "dimensions": 1024,
        "normalized": True,
        "input": ["Backend Python"],
    }
    assert requests[1][2]["task"] == "retrieval.query"
    assert requests[1][2]["input"] == ["Python JD"]


def test_embed_text_does_not_fallback_to_gemini_and_respects_disabled():
    no_jina = Settings(embedding_api_key="", jina_api_key="", gemini_api_key="gemini-only-key")
    with pytest.raises(EmbeddingFailure, match="JINA_API_KEY"):
        asyncio.run(embed_text(no_jina, "CV text", "RETRIEVAL_DOCUMENT"))

    disabled = Settings(embedding_enabled=False, embedding_api_key="jina-key")
    with pytest.raises(EmbeddingFailure, match="đang bị tắt"):
        asyncio.run(embed_text(disabled, "CV text", "RETRIEVAL_DOCUMENT"))
