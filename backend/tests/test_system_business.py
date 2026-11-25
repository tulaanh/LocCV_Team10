from .conftest import headers
from .fakes import docx_bytes
from .test_workflows import apply, process


def test_closed_job_blocks_all_new_intake_but_existing_reviews_remain_available(client, app, job, cv):
    application = apply(client, job, cv)
    assert process(app)
    assert client.post(f"/api/jobs/{job['id']}/close", headers=headers("recruiter")).status_code == 200
    assert client.post(f"/api/jobs/{job['id']}/cv-imports", headers=headers("recruiter"), data={"authorized": "true"}, files={"files": ("new.docx", docx_bytes())}).status_code == 409
    assert client.post(f"/api/jobs/{job['id']}/cv-imports/text", headers=headers("recruiter"), json={"authorized": True, "name": "Imported", "text": "Synthetic React TypeScript applicant with projects and experience."}).status_code == 409
    assert client.post(f"/api/jobs/{job['id']}/applications", headers=headers(), json={"cvId": cv["id"], "agreed": True}).status_code == 409
    response = client.patch(f"/api/applications/{application['id']}/status", headers=headers("recruiter"), json={"status": "reviewing"})
    assert response.status_code == 200 and response.json()["status"] == "reviewing"
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["total"] == 1


def test_status_is_persisted_visible_to_candidate_and_never_changes_ai_result(client, app, job, cv):
    application = apply(client, job, cv)
    assert process(app)
    endpoint = f"/api/applications/{application['id']}/status"
    before = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    for status in ("reviewing", "shortlisted", "hired", "rejected", "received"):
        assert client.patch(endpoint, headers=headers("other-recruiter"), json={"status": status}).status_code == 403
        assert client.patch(endpoint, headers=headers(), json={"status": status}).status_code == 403
        response = client.patch(endpoint, headers=headers("recruiter"), json={"status": status})
        assert response.status_code == 200 and response.json()["status"] == status
        candidate = client.get("/api/me/applications", headers=headers()).json()["items"][0]
        assert candidate["status"] == status
    after = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    assert before["id"] == after["id"] and before["recommendation"] == after["recommendation"] and before["result"] == after["result"]
    assert client.patch(endpoint, headers=headers("recruiter"), json={"status": "unknown"}).status_code == 422
