from datetime import timedelta
from dataclasses import replace

import numpy as np
import pytest
from sqlalchemy import func, select

from backend.criterion_embeddings import DIMENSIONS
from backend.job_availability import job_today
from backend.models import CV, CareerProfile, Job, JobRecommendationVector, now
from backend.recommendation_worker import refresh_vectors
from .conftest import headers
from .fakes import docx_bytes

PROFILE = "/api/me/career-profile"
FEED = "/api/me/job-recommendations"


def test_new_candidate_onboarding_can_be_dismissed(client):
    initial = client.get("/api/me", headers=headers()).json()
    assert initial["careerOnboardingPending"] is True
    assert client.post("/api/me/career-onboarding/complete", headers=headers()).status_code == 200
    assert client.get("/api/me", headers=headers()).json()["careerOnboardingPending"] is False
    assert client.post("/api/me/career-onboarding/complete", headers=headers("recruiter")).status_code == 403


def put_profile(client, **fields):
    result = client.put(PROFILE, json=fields, headers=headers())
    assert result.status_code == 200, result.text
    return result.json()


def feed(client, role="candidate"):
    response = client.get(FEED, headers=headers(role))
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def create_job(client, job_body, **changes):
    result = client.post("/api/jobs", json={**job_body, **changes}, headers=headers("recruiter"))
    assert result.status_code == 201, result.text
    return result.json()


def test_private_profile_and_cv_preview(client, app, job):
    assert client.get(PROFILE).status_code == 401
    assert client.get(PROFILE, headers=headers("recruiter")).status_code == 403
    client.patch("/api/me", headers=headers(), json={"name": "Ứng viên", "location": "Hà Nội"})
    initial = client.get(PROFILE, headers=headers()).json()
    assert initial["location"] == "Hà Nội"
    assert not initial["embeddingAllowed"]
    assert feed(client)["personalized"]

    cv = {"file": ("skills.docx", docx_bytes(
        "Tôi dùng ReactJS, SQL, TypeScript và JavaScript. Có hai năm làm sản phẩm."
    ))}
    endpoint = f"{PROFILE}/cv-preview"
    assert client.post(endpoint, files=cv).status_code == 401
    assert client.post(endpoint, headers=headers("recruiter"), files=cv).status_code == 403
    preview = client.post(endpoint, headers=headers(), files=cv)
    assert preview.status_code == 200
    assert preview.json()["skills"] == ["React", "SQL", "TypeScript", "JavaScript"]
    assert client.post(endpoint, headers=headers(), files={"file": ("invalid.docx", b"broken")}).status_code == 422
    assert not app.state.storage.objects
    with app.state.sessions() as db:
        assert db.scalar(select(func.count()).select_from(CV)) == 0
    assert client.get(PROFILE, headers=headers()).json()["skills"] == []
    edited = put_profile(client, skills=["ReactJS"], industry=job["category"], experience="Dự án cá nhân",
                         education="Đại học", certifications="Chứng chỉ", projects="Trang web")
    assert client.get(PROFILE, headers=headers()).json() == edited
    assert client.get(PROFILE, headers=headers("other")).json()["skills"] == []
    item = feed(client)["items"][0]
    assert item["skillCoverage"] == 50
    assert item["matchedSkills"] == ["React"]
    assert item["unconfirmedSkills"] == ["TypeScript"]
    assert "1/2" in item["reason"]


def test_eligibility_dismissals_and_exploration(client, job, job_body, cv):
    assert feed(client)["items"][0]["job"]["id"] == job["id"]
    assert not feed(client)["personalized"]
    expired = create_job(client, job_body, title="Tin cũ hết hạn", expiresOn=str(job_today() - timedelta(days=1)))
    inclusive = create_job(client, job_body, title="Tin còn mở hôm nay", expiresOn=str(job_today()))
    closed = create_job(client, job_body, title="Tin đã đóng", isOpen=False)
    for index in range(9):
        create_job(client, job_body, title=f"Frontend React {index}")
    alternative = create_job(client, job_body, title="Thiết kế giao diện React", category="Thiết kế",
                             workMode="hybrid", salaryMin=15_000_000, salaryMax=20_000_000)
    put_profile(client, skills=["React", "TypeScript"], industry=job["category"])
    items = feed(client)["items"]
    assert len(items) == 8
    assert [item["job"]["id"] for item in items if item["exploration"]] == [alternative["id"]]
    assert items[-1]["exploration"]

    expired_detail = client.get(f"/api/jobs/{expired['id']}?includeRelated=true").json()
    assert expired_detail["isExpired"] and not expired_detail["acceptingApplications"]
    assert inclusive["acceptingApplications"]
    assert client.get("/api/jobs", params={"q": expired["title"]}).json()["items"] == []
    related = client.get(f"/api/jobs/{job['id']}?includeRelated=true").json()["relatedJobs"]
    assert {row["id"] for row in related}.isdisjoint({closed["id"], expired["id"]})
    application = {"cvId": cv["id"], "agreed": True}
    assert client.post(f"/api/jobs/{expired['id']}/applications", headers=headers(), json=application).status_code == 409

    job_id = items[0]["job"]["id"]
    dismissal = f"{FEED}/{job_id}/dismissal"
    for _ in range(2):
        assert client.put(dismissal, headers=headers()).json()["dismissed"]
    assert job_id not in {row["job"]["id"] for row in feed(client)["items"]}
    assert client.delete(dismissal, headers=headers("other")).status_code == 200
    assert job_id not in {row["job"]["id"] for row in feed(client)["items"]}
    assert not client.delete(dismissal, headers=headers()).json()["dismissed"]
    assert job_id in {row["job"]["id"] for row in feed(client)["items"]}
    assert client.post(f"/api/jobs/{job_id}/applications", headers=headers(), json=application).status_code == 201
    assert job_id not in {row["job"]["id"] for row in feed(client)["items"]}


def test_preferences_and_duplicate_website_applications(client, app, job, job_body, cv):
    known = create_job(client, job_body, title="A known", workMode="remote", salaryMax=25_000_000)
    unknown = create_job(client, job_body, title="B unknown")
    another = create_job(client, job_body, title="C also known", workMode="remote", salaryMax=25_000_000)
    with app.state.sessions.begin() as db:
        for row in db.scalars(select(Job)):
            row.created_at = now() - timedelta(days=1)
        # Tie-break after a single applicant is the stable job id, not submission count.
        timestamp = now()
        db.get(Job, known["id"]).created_at = timestamp + timedelta(seconds=1)
        db.get(Job, another["id"]).created_at = timestamp
    for target, count in ((known, 2), (another, 1)):
        for _ in range(count):
            response = client.post(f"/api/jobs/{target['id']}/applications",
                                   headers=headers(), json={"cvId": cv["id"], "agreed": True})
            assert response.status_code == 201
    client.put(PROFILE, headers=headers("other"), json={"workMode": "remote", "salaryExpectation": 20_000_000})
    ids = [item["job"]["id"] for item in feed(client, "other")["items"]]
    assert ids.index(known["id"]) < ids.index(another["id"]) < ids.index(unknown["id"])


class StubEmbedder:
    def __init__(self, before_return=None):
        self.inputs = []
        self.before_return = before_return

    def embed(self, texts, *, query):
        self.inputs += texts
        if self.before_return:
            self.before_return()
        vectors = np.zeros((len(texts), DIMENSIONS), dtype=np.float32)
        vectors[:, 0] = 1
        return vectors


def test_embedding_refresh_revocation_and_provider_failure(app, client, job, job_body):
    sessions = app.state.sessions
    private = "PRIVATE_person@example.invalid"
    fields = dict(skills=["ReactJS", private], experience=private, education=private,
                  projects=private, targetRole=private, experienceYears=3, industry=job["category"])
    put_profile(client, **fields)
    embedder = StubEmbedder()
    assert refresh_vectors(sessions, embedder) == 1
    assert len(embedder.inputs) == 1
    baseline = feed(client)

    put_profile(client, **fields, embeddingAllowed=True)
    assert feed(client) == baseline

    class FailingEmbedder:
        def embed(self, *args, **kwargs):
            raise TimeoutError()

    with pytest.raises(TimeoutError):
        refresh_vectors(sessions, FailingEmbedder())
    assert feed(client) == baseline
    assert refresh_vectors(sessions, embedder) == 1
    assert embedder.inputs[-1] == f"React\n{job['category']}\n3–5 năm"
    assert all(private not in value for value in embedder.inputs)
    with sessions() as db:
        original = db.get(JobRecommendationVector, job["id"]).content_hash
        assert db.get(CareerProfile, "candidate-1").embedding

    edited = client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json={
        **job_body, "description": ["Nội dung mới về giao diện."],
    })
    assert edited.status_code == 200
    put_profile(client, **{**fields, "skills": ["TypeScript"]}, embeddingAllowed=True)
    assert refresh_vectors(sessions, StubEmbedder(lambda: put_profile(client, **fields))) == 2
    with sessions() as db:
        assert db.get(CareerProfile, "candidate-1").embedding is None
        assert db.get(CareerProfile, "candidate-1").embedding_hash is None
        assert db.get(JobRecommendationVector, job["id"]).content_hash != original
    assert refresh_vectors(sessions, embedder) == 0


def test_rollout_flag_keeps_profile_editable(app, client, monkeypatch):
    monkeypatch.setattr(app.state, "settings", replace(app.state.settings, recommendations_enabled=False))
    assert client.get("/api/config").json()["recommendationsEnabled"] is False
    assert client.get(FEED, headers=headers()).status_code == 404
    assert put_profile(client, skills=["SQL"])["skills"] == ["SQL"]


def test_production_always_enables_recommendations(app, client, monkeypatch, job):
    monkeypatch.setattr(app.state, "settings", replace(
        app.state.settings, app_env="production", recommendations_enabled=False,
    ))
    assert client.get("/api/config").json()["recommendationsEnabled"] is True
    assert client.get(FEED).status_code == 401
    assert feed(client)["items"][0]["job"]["id"] == job["id"]


def test_embedding_changes_rank_and_save_is_used_as_a_signal(client, app, job, job_body):
    semantic = create_job(client, job_body, title="UI Engineer", description=["Semantic UI posting."])
    different = create_job(client, job_body, title="Tư vấn kinh doanh", category="Kinh doanh", skills=["Excel"])
    put_profile(client, targetRole=job["title"], skills=["React"], embeddingAllowed=True)
    assert feed(client)["items"][0]["job"]["id"] == job["id"]

    class RankedEmbedder:
        def embed(self, texts, *, query):
            vectors = np.zeros((len(texts), DIMENSIONS), dtype=np.float32)
            for index, value in enumerate(texts):
                coordinate = 0 if value == "React" or value.startswith("UI Engineer") else 1
                vectors[index, coordinate] = 1
            return vectors

    assert refresh_vectors(app.state.sessions, RankedEmbedder()) == 4
    assert feed(client)["items"][0]["job"]["id"] == semantic["id"]

    assert not feed(client, "other")["personalized"]
    assert client.put(f"/api/me/saved-jobs/{job['id']}", headers=headers("other")).status_code == 200
    saved_feed = feed(client, "other")
    assert saved_feed["personalized"]
    ids = [item["job"]["id"] for item in saved_feed["items"]]
    assert ids.index(semantic["id"]) < ids.index(different["id"])
