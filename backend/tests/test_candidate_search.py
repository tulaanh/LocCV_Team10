from sqlalchemy import select

from backend.models import CVEmbedding, JobEmbedding
from .conftest import headers


def test_candidate_search_requires_opt_in_and_keeps_ai_consent_separate(client, app, job, cv):
    settings = app.state.settings
    vector = [1.0] + [0.0] * (settings.embedding_dimensions - 1)
    endpoint = f"/api/jobs/{job['id']}/candidate-search"
    assert client.get(endpoint, headers=headers("recruiter")).json()["items"] == []
    with app.state.sessions() as db:
        db.add(CVEmbedding(
            cv_id=cv["id"], model=settings.embedding_model,
            dimensions=settings.embedding_dimensions, embedding=vector,
        ))
        db.add(JobEmbedding(
            job_id=job["id"], revision=job["revision"], model=settings.embedding_model,
            dimensions=settings.embedding_dimensions, embedding=vector,
        ))
        db.commit()

    assert client.post(
        f"{endpoint}/{cv['id']}/import", headers=headers("recruiter")
    ).status_code == 404
    assert client.patch(
        f"/api/cvs/{cv['id']}/discoverability",
        headers=headers("other"),
        json={"discoverable": True},
    ).status_code == 404

    changed = client.patch(
        f"/api/cvs/{cv['id']}/discoverability",
        headers=headers(),
        json={"discoverable": True},
    )
    assert changed.status_code == 200 and changed.json()["discoverable"] is True
    result = client.get(endpoint, headers=headers("recruiter")).json()
    assert [item["cvId"] for item in result["items"]] == [cv["id"]]

    imported = client.post(
        f"{endpoint}/{cv['id']}/import", headers=headers("recruiter")
    )
    assert imported.status_code == 201
    assert imported.json()["aiConsent"] is False
    assert imported.json()["analysis"] is None

    changed = client.patch(
        f"/api/cvs/{cv['id']}/discoverability",
        headers=headers(),
        json={"discoverable": False},
    )
    assert changed.status_code == 200 and changed.json()["discoverable"] is False
    assert client.get(endpoint, headers=headers("recruiter")).json()["items"] == []
    with app.state.sessions() as db:
        assert db.scalar(select(CVEmbedding.id).where(CVEmbedding.cv_id == cv["id"])) is None
