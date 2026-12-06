"""Recommendation embedding batches. Ranking never waits for this worker."""
import asyncio
import logging

from sqlalchemy import or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from .job_availability import accepts_applications, eligible_jobs
from .models import CareerProfile, Job, JobRecommendationVector
from .recommendations import (
    MODEL, candidate_embedding_text, content_hash, job_embedding_text, matching_vector, skill_catalog,
)

logger = logging.getLogger("uvicorn.error").getChild("recommendations")


def conflict_insert(db, model):
    insert = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
    return insert(model)


def refresh_vectors(sessions, embedder):
    with sessions.begin() as db:
        jobs = db.scalars(
            select(Job).outerjoin(JobRecommendationVector, matching_vector())
            .where(eligible_jobs(), JobRecommendationVector.job_id.is_(None))
            .order_by(Job.created_at.desc(), Job.id).limit(8)
        ).all()
        profiles = db.scalars(
            select(CareerProfile).where(
                CareerProfile.embedding_allowed.is_(True), CareerProfile.embedding_hash.is_not(None),
                or_(CareerProfile.embedding_version.is_(None), CareerProfile.embedding_version != MODEL),
            ).order_by(CareerProfile.candidate_id).limit(8)
        ).all()
        catalog = skill_catalog(db) if profiles else {}
        profile_inputs = []
        for profile in profiles:
            value = candidate_embedding_text(profile.details, catalog)
            fingerprint = content_hash(value) if value else None
            if fingerprint != profile.embedding_hash:
                # The skill catalog may change after a profile is saved.
                changed = db.execute(update(CareerProfile).where(
                    CareerProfile.candidate_id == profile.candidate_id,
                    CareerProfile.embedding_allowed.is_(True),
                    CareerProfile.embedding_hash == profile.embedding_hash,
                ).values(embedding_hash=fingerprint, embedding_version=None, embedding=None))
                if not changed.rowcount:
                    continue
            if value:
                profile_inputs.append((profile.candidate_id, fingerprint, value))
    inputs = [job_embedding_text(job) for job in jobs] + [value for _, _, value in profile_inputs]
    if not inputs:
        return 0
    vectors = embedder.embed(inputs, query=False)
    with sessions.begin() as db:
        for job, value, vector in zip(jobs, inputs, vectors):
            current = db.scalar(select(Job).where(Job.id == job.id).with_for_update())
            if current is None or current.recommendation_key != job.recommendation_key or not accepts_applications(current):
                continue
            fields = dict(version=MODEL, source_key=job.recommendation_key,
                          content_hash=content_hash(value), embedding=vector.astype("<f4").tobytes())
            db.execute(conflict_insert(db, JobRecommendationVector).values(job_id=job.id, **fields)
                       .on_conflict_do_update(index_elements=["job_id"], set_=fields))
        for (candidate_id, fingerprint, _), vector in zip(profile_inputs, vectors[len(jobs):], strict=True):
            # A saved edit or revocation supersedes any request already in flight.
            db.execute(update(CareerProfile).where(
                CareerProfile.candidate_id == candidate_id,
                CareerProfile.embedding_allowed.is_(True),
                CareerProfile.embedding_hash == fingerprint,
            ).values(embedding_version=MODEL, embedding=vector.astype("<f4").tobytes()))
    return len(inputs)


def embed_job_now(sessions, embedder, job_id: str) -> str:
    """Immediately embed a single newly created or updated Job into job_recommendation_vectors.

    Never raises so background tasks cannot break job posting when Jina is unconfigured or unavailable.
    """
    if embedder is None:
        return "skipped"
    if hasattr(embedder, "_api_key") and not getattr(embedder, "_api_key"):
        return "skipped"
    with sessions() as db:
        job = db.get(Job, job_id)
        if job is None or not accepts_applications(job):
            return "skipped"
        value = job_embedding_text(job)
        if not value:
            return "skipped"
        fingerprint = content_hash(value)
        source_key = job.recommendation_key
        existing = db.get(JobRecommendationVector, job_id)
        if (
            existing is not None
            and existing.version == MODEL
            and existing.source_key == source_key
            and existing.content_hash == fingerprint
        ):
            return "cached"
    try:
        vectors = embedder.embed([value], query=False)
        if len(vectors) != 1:
            raise ValueError("Expected a single embedding vector for job")
        vector_bytes = vectors[0].astype("<f4").tobytes()
    except Exception as error:
        logger.warning("job_embedding_immediate_failed job_id=%s type=%s", job_id, type(error).__name__)
        return "failed"
    with sessions.begin() as db:
        current = db.scalar(select(Job).where(Job.id == job_id).with_for_update())
        if current is None or current.recommendation_key != source_key or not accepts_applications(current):
            return "stale"
        fields = dict(
            version=MODEL,
            source_key=source_key,
            content_hash=fingerprint,
            embedding=vector_bytes,
        )
        db.execute(
            conflict_insert(db, JobRecommendationVector)
            .values(job_id=job_id, **fields)
            .on_conflict_do_update(index_elements=["job_id"], set_=fields)
        )
    return "ready"


async def refresh_loop(sessions, embedder):
    delay = 30
    while True:
        try:
            batch = asyncio.create_task(asyncio.to_thread(refresh_vectors, sessions, embedder))
            try:
                count = await asyncio.shield(batch)
            except asyncio.CancelledError:
                await asyncio.gather(batch, return_exceptions=True)
                raise
            delay = 10 if count else 30
        except Exception as error:
            logger.warning("recommendation_embedding_batch_failed type=%s", type(error).__name__)
            delay = min(300, delay * 2)
        await asyncio.sleep(delay)
