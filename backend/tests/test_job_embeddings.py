"""Tests for immediate automatic JD embedding into job_recommendation_vectors."""
import numpy as np

from backend.criterion_embeddings import DIMENSIONS
from backend.models import JobRecommendationVector
from backend.recommendations import MODEL
from .conftest import headers


class FakeCriteriaEmbedder:
    def __init__(self):
        self.calls = 0
        self.inputs: list[list[str]] = []

    def embed(self, texts: list[str], *, query: bool) -> np.ndarray:
        self.calls += 1
        self.inputs.append(list(texts))
        vec = np.ones((len(texts), DIMENSIONS), dtype=np.float32)
        vec /= np.linalg.norm(vec, axis=1, keepdims=True)
        return vec


class FailingCriteriaEmbedder:
    def embed(self, texts: list[str], *, query: bool) -> np.ndarray:
        raise RuntimeError("Upstream Jina error")


def _create_company(client):
    res = client.put(
        "/api/me/company",
        json={"name": "Tech Viet", "info": "Cong ty phan mem", "location": "Hà Nội"},
        headers=headers("recruiter"),
    )
    assert res.status_code == 200, res.text


def test_create_job_immediately_embeds_and_caches_unchanged_updates(app, client, job_body):
    embedder = FakeCriteriaEmbedder()
    app.state.criteria_embedder = embedder
    _create_company(client)

    res = client.post("/api/jobs", json=job_body, headers=headers("recruiter"))
    assert res.status_code == 201, res.text
    job_id = res.json()["id"]
    assert embedder.calls == 1

    meta = client.get(f"/api/jobs/{job_id}/embedding", headers=headers("recruiter"))
    assert meta.status_code == 200
    body = meta.json()
    assert body["jobId"] == job_id
    assert body["status"] == "ready"
    assert body["model"] == MODEL
    assert body["dimension"] == DIMENSIONS

    with app.state.sessions() as db:
        row = db.get(JobRecommendationVector, job_id)
        assert row is not None
        assert len(row.embedding) == DIMENSIONS * 4

    # Updating only benefits (not in job_embedding_text) hits cache without re-calling Jina.
    res_same = client.put(
        f"/api/jobs/{job_id}",
        json={**job_body, "benefits": ["Bảo hiểm sức khỏe"]},
        headers=headers("recruiter"),
    )
    assert res_same.status_code == 200
    assert embedder.calls == 1

    # Updating skills triggers immediate re-embedding with a new content hash.
    res_updated = client.put(
        f"/api/jobs/{job_id}",
        json={**job_body, "skills": ["React", "TypeScript", "Next.js"]},
        headers=headers("recruiter"),
    )
    assert res_updated.status_code == 200
    assert embedder.calls == 2

    meta2 = client.get(f"/api/jobs/{job_id}/embedding", headers=headers("recruiter"))
    assert meta2.status_code == 200
    assert meta2.json()["status"] == "ready"
    assert meta2.json()["contentHash"] != body["contentHash"]


def test_embedding_failure_does_not_block_job_creation(app, client, job_body):
    app.state.criteria_embedder = FailingCriteriaEmbedder()
    _create_company(client)

    res = client.post("/api/jobs", json=job_body, headers=headers("recruiter"))
    assert res.status_code == 201, res.text
    job_id = res.json()["id"]

    meta = client.get(f"/api/jobs/{job_id}/embedding", headers=headers("recruiter"))
    assert meta.status_code == 200
    assert meta.json() == {"jobId": job_id, "status": "not_embedded", "dimension": 0}


def test_embedding_status_requires_job_owner(app, client, job_body):
    app.state.criteria_embedder = FakeCriteriaEmbedder()
    _create_company(client)

    res = client.post("/api/jobs", json=job_body, headers=headers("recruiter"))
    assert res.status_code == 201
    job_id = res.json()["id"]

    assert client.get(f"/api/jobs/{job_id}/embedding", headers=headers("other-recruiter")).status_code == 403
    assert client.get(f"/api/jobs/{job_id}/embedding", headers=headers("candidate")).status_code == 403


def test_unconfigured_embedder_leaves_not_embedded_status(client, job):
    meta = client.get(f"/api/jobs/{job['id']}/embedding", headers=headers("recruiter"))
    assert meta.status_code == 200
    assert meta.json() == {"jobId": job["id"], "status": "not_embedded", "dimension": 0}
