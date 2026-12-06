"""Jina embeddings stored in Supabase pgvector with a SQLite test fallback."""
import json
import math
from unicodedata import normalize

import httpx
from sqlalchemy import select, text

from .criterion_embeddings import EMBEDDING_URL
from .models import CV, CVEmbedding, Job, JobEmbedding

JINA_TASK_TYPES = {
    "RETRIEVAL_DOCUMENT": "retrieval.passage",
    "retrieval.passage": "retrieval.passage",
    "RETRIEVAL_QUERY": "retrieval.query",
    "retrieval.query": "retrieval.query",
}


class EmbeddingFailure(Exception):
    pass


def job_text(job: Job) -> str:
    parts = [job.title, *job.description, *job.requirements, *job.skills, job.experience]
    return "\n".join(part.strip() for part in parts if part and part.strip())


async def embed_text(settings, text: str, task_type: str, client: httpx.AsyncClient | None = None) -> list[float]:
    if not settings.embedding_enabled:
        raise EmbeddingFailure("Embedding đang bị tắt.")
    api_key = settings.embedding_api_key or settings.jina_api_key
    if not api_key:
        raise EmbeddingFailure("Chưa cấu hình JINA_API_KEY hoặc EMBEDDING_API_KEY.")
    jina_task = JINA_TASK_TYPES.get(task_type)
    if not jina_task:
        raise EmbeddingFailure(f"Loại tác vụ embedding không hợp lệ: {task_type}")
    cleaned = " ".join(normalize("NFC", text).split())
    if not cleaned:
        raise EmbeddingFailure("Nội dung trống, không thể tạo embedding.")

    async def _post(http_client: httpx.AsyncClient):
        response = await http_client.post(
            EMBEDDING_URL,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.embedding_model,
                "task": jina_task,
                "dimensions": settings.embedding_dimensions,
                "normalized": True,
                "input": [cleaned],
            },
        )
        response.raise_for_status()
        return response.json()

    try:
        if client is not None:
            payload = await _post(client)
        else:
            async with httpx.AsyncClient(timeout=settings.ai_timeout) as http_client:
                payload = await _post(http_client)
        values = payload["data"][0]["embedding"]
        if (
            not isinstance(values, list)
            or len(values) != settings.embedding_dimensions
            or not all(isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) for value in values)
        ):
            raise EmbeddingFailure("Embedding provider trả về vector không đúng kích thước.")
        return [float(value) for value in values]
    except EmbeddingFailure:
        raise
    except Exception as error:
        raise EmbeddingFailure("Không tạo được embedding từ Jina.") from error


async def ensure_embeddings(db, cv: CV, job: Job, settings):
    cv_embedding = await ensure_cv_embedding(db, cv, settings)
    job_embedding = await ensure_job_embedding(db, job, settings)
    return cv_embedding, job_embedding


async def ensure_cv_embedding(db, cv: CV, settings):
    cv_embedding = db.scalar(select(CVEmbedding).where(CVEmbedding.cv_id == cv.id))
    if not cv_embedding or cv_embedding.model != settings.embedding_model or cv_embedding.dimensions != settings.embedding_dimensions:
        vector = await embed_text(settings, cv.text, "RETRIEVAL_DOCUMENT")
        if cv_embedding:
            cv_embedding.model, cv_embedding.dimensions, cv_embedding.embedding = settings.embedding_model, settings.embedding_dimensions, vector
        else:
            cv_embedding = CVEmbedding(cv_id=cv.id, model=settings.embedding_model, dimensions=settings.embedding_dimensions, embedding=vector)
            db.add(cv_embedding)
    db.flush()
    return cv_embedding


async def ensure_job_embedding(db, job: Job, settings):
    job_embedding = db.scalar(select(JobEmbedding).where(
        JobEmbedding.job_id == job.id,
        JobEmbedding.revision == job.revision,
        JobEmbedding.model == settings.embedding_model,
    ))
    if not job_embedding:
        vector = await embed_text(settings, job_text(job), "RETRIEVAL_QUERY")
        job_embedding = JobEmbedding(job_id=job.id, revision=job.revision, model=settings.embedding_model,
                                     dimensions=settings.embedding_dimensions, embedding=vector)
        db.add(job_embedding)
    db.flush()
    return job_embedding


def cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(a * b for a, b in zip(left, right))
    denominator = math.sqrt(sum(value * value for value in left)) * math.sqrt(sum(value * value for value in right))
    return round(max(-1.0, min(1.0, numerator / denominator)), 6) if denominator else 0.0


def vector_from(value) -> list[float]:
    if isinstance(value, str):
        return json.loads(value)
    return list(value)


def database_similarity(db, cv_id: str, job_id: str, revision: int, model: str, fallback: float) -> float:
    """Use pgvector's cosine operator in production; keep SQLite tests deterministic."""
    if db.get_bind().dialect.name != "postgresql":
        return fallback
    value = db.execute(text(
        "SELECT 1 - (cv.embedding <=> job.embedding) "
        "FROM cv_embeddings AS cv "
        "JOIN job_embeddings AS job ON job.model = cv.model "
        "WHERE cv.cv_id = :cv_id AND job.job_id = :job_id "
        "AND job.revision = :revision AND job.model = :model"
    ), {"cv_id": cv_id, "job_id": job_id, "revision": revision, "model": model}).scalar()
    return round(float(value), 6) if value is not None else fallback
