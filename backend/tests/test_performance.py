from dataclasses import replace
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import event

from backend.auth import get_identity
from backend.ai import job_snapshot, PROMPT_VERSION
from backend.models import Analysis, Application, CV, Job
from backend.routes.jobs import assign_job
from backend.schemas import JobInput
from .conftest import headers


def test_lists_use_bounded_queries_and_do_not_load_cv_text(client, app, job, cv, job_body):
    with app.state.sessions() as db:
        original = db.get(Job, job["id"])
        for i in range(20):
            extra = Job(company_id=original.company_id, revision=1)
            assign_job(extra, JobInput.model_validate(job_body)); db.add(extra)
            document = CV(owner_id="candidate-1", filename=f"synthetic-{i}.docx", content_hash="x" * 64, text="Synthetic CV text " * 500)
            db.add(document); db.flush()
            application = Application(job_id=original.id, cv_id=document.id, source="recruiter_upload", candidate_name=f"Candidate {i}")
            db.add(application); db.flush()
            for version in range(2):
                db.add(Analysis(application_id=application.id, job_id=original.id, revision=1, cache_key=str(version), model=app.state.settings.analysis_model,
                    prompt_version=PROMPT_VERSION, snapshot=job_snapshot(original), status="completed",
                    score=10 if version == 0 else 3000, recommendation="hold" if version == 0 else "interview",
                    created_at=datetime(2026, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=version)))
        db.commit()
    queries = []
    def track(conn, cursor, statement, parameters, context, many):
        if statement.lstrip().upper().startswith("SELECT"): queries.append(statement)
    event.listen(app.state.engine, "before_cursor_execute", track)
    try:
        result = client.get("/api/jobs?pageSize=20")
        assert result.status_code == 200 and len(result.json()["items"]) == 20
        assert result.headers.get("content-encoding") == "gzip"
        assert len(queries) == 1
        outside_page = client.get("/api/jobs?page=3&pageSize=20")
        assert outside_page.json() == {"items": [], "total": 21, "page": 3, "pageSize": 20}
        queries.clear()
        result = client.get(f"/api/jobs/{job['id']}/applications?pageSize=20", headers=headers("recruiter"))
        assert result.status_code == 200 and len(result.json()["items"]) == 20
        assert all(row["analysis"]["recommendation"] == "interview" for row in result.json()["items"])
        assert len(queries) <= 9
        assert not any("cvs.text" in query for query in queries)
        queries.clear()
        report = client.get(f"/api/jobs/{job['id']}/insights", headers=headers("recruiter")).json()
        assert report["total"] == report["manualOnly"] == 20
        assert report["completed"] == 40 and report["recommendations"]["interview"] == 20
        assert len(queries) == 4
    finally:
        event.remove(app.state.engine, "before_cursor_execute", track)


def test_job_detail_loads_related_jobs_in_one_query(client, app, job, job_body):
    owner = headers("recruiter")
    other = headers("other-recruiter")
    same_company = client.post("/api/jobs", headers=owner, json={**job_body, "category": "Marketing"}).json()
    closed = client.post("/api/jobs", headers=owner, json=job_body).json()
    assert client.post(f"/api/jobs/{closed['id']}/close", headers=owner).is_success
    assert client.put("/api/me/company", headers=other, json={"name": "Another company"}).is_success
    same_category = client.post("/api/jobs", headers=other, json=job_body).json()

    queries = []
    def track(conn, cursor, statement, parameters, context, many):
        if statement.lstrip().upper().startswith("SELECT"):
            queries.append(statement)

    endpoint = f"/api/jobs/{job['id']}"
    event.listen(app.state.engine, "before_cursor_execute", track)
    try:
        response = client.get(endpoint + "?includeRelated=true")
        assert len(queries) == 1
    finally:
        event.remove(app.state.engine, "before_cursor_execute", track)
    assert response.status_code == 200 and response.json()["id"] == job["id"]
    related = response.json()["relatedJobs"]
    assert [item["id"] for item in related] == [same_company["id"], same_category["id"]]
    assert all("description" not in item and "criteria" not in item for item in related)
    assert "relatedJobs" not in client.get(endpoint).json()
    assert client.get("/api/jobs/missing?includeRelated=true").status_code == 404


def test_overview_keeps_role_and_ownership_checks(client, job):
    assert client.get("/api/me/recruiter-overview").status_code == 401
    assert client.get("/api/me/recruiter-overview", headers=headers()).status_code == 403
    result = client.get("/api/me/recruiter-overview", headers=headers("recruiter")).json()
    assert result["company"]["name"] == job["company"] and result["jobs"]["total"] == 1
    other = client.get("/api/me/recruiter-overview", headers=headers("other-recruiter")).json()
    assert other["company"] is None and other["jobs"]["total"] == 0


def test_pooled_auth_rechecks_token_and_does_not_retain_user_headers(client, app, monkeypatch):
    app.dependency_overrides.pop(get_identity)
    app.state.settings = replace(app.state.settings, supabase_url="https://auth.invalid", supabase_anon_key="public")
    calls = []
    def get(url, headers, timeout):
        calls.append(headers)
        if len(calls) == 1:
            return httpx.Response(200, json={"id": "verified", "email": "verified@example.invalid", "user_metadata": {"role": "candidate"}})
        return httpx.Response(401)
    monkeypatch.setattr(app.state.service_http, "get", get)
    assert client.get("/api/me", headers=headers("same-token")).status_code == 200
    assert client.get("/api/me", headers=headers("same-token")).status_code == 401
    assert len(calls) == 2 and "Authorization" not in app.state.service_http.headers
