import asyncio
import io

import pytest
from fastapi import HTTPException
from pypdf import PdfWriter
from sqlalchemy import select

from backend.ai import AnalysisWorker, GeminiAnalyzer, InvalidAIOutput
from backend.files import extract_text
from backend.models import Analysis
from .conftest import headers
from .fakes import docx_bytes, fake_analysis


def apply(client, job, cv, ai=True):
    response = client.post(f"/api/jobs/{job['id']}/applications", headers=headers(), json={"cvId": cv["id"], "agreed": True, "aiConsent": ai, "cover": "A relevant introduction"})
    assert response.status_code == 201, response.text
    return response.json()


def process(app):
    worker = AnalysisWorker(app.state.sessions, app.state.analyzer, app.state.settings)
    return asyncio.run(worker.run_once())


def test_search_pagination_validation(client, job):
    result = client.get("/api/jobs?q=REACT&pageSize=1").json()
    assert result["total"] == 1 and len(result["items"]) == 1
    assert client.get("/api/jobs?location=Đà Nẵng").json()["total"] == 0
    assert client.get("/api/jobs?q=" + "a" * 101).status_code == 422
    assert client.get("/api/jobs?page=0").status_code == 422
    assert client.get("/api/jobs/missing").status_code == 404


def test_auth_and_ownership(client, job, cv, job_body):
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers=headers("expired")).status_code == 401
    assert client.post("/api/jobs", headers=headers(), json=job_body).status_code == 403
    assert client.put(f"/api/jobs/{job['id']}", headers=headers("other-recruiter"), json=job_body).status_code == 403
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers("other")).status_code == 403
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers("recruiter")).status_code == 403
    assert client.get("/api/cvs", headers=headers("other")).json() == {"items": [], "total": 0}
    assert client.get("/api/cvs", headers=headers("recruiter")).status_code == 403
    assert client.get("/api/config").json().keys() == {"supabaseUrl", "supabaseAnonKey", "configured", "aiService", "aiEnabled", "recommendationsEnabled", "localMode"}


@pytest.mark.parametrize("text", ["", "  ", "a" * 29, "a" * 30001, "\x00" * 30])
def test_text_cv_rejects_invalid_content(client, app, text):
    assert client.post("/api/cvs/text", headers=headers(), json={"text": text}).status_code == 422
    assert not app.state.storage.objects


def test_text_cv_application_storage_and_permissions(client, app, job):
    text = "Ứng viên React với kinh nghiệm TypeScript và phát triển ứng dụng."
    response = client.post("/api/cvs/text", headers=headers(), json={"text": f"  {text}  "})
    assert response.status_code == 201, response.text
    cv = response.json()
    assert cv["filename"] == "CV-van-ban.txt"
    assert list(app.state.storage.objects.values()) == [(text.encode("utf-8"), "text/plain; charset=utf-8")]
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers()).status_code == 200
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers("other")).status_code == 403
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers("recruiter")).status_code == 403
    apply(client, job, cv)
    assert process(app)
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers("recruiter")).status_code == 200
    assert client.delete(f"/api/cvs/{cv['id']}", headers=headers()).status_code == 409
    assert client.post("/api/cvs/text", headers=headers("recruiter"), json={"text": text}).status_code == 403


def test_delete_unlinked_text_cv(client, app):
    cv = client.post("/api/cvs/text", headers=headers(), json={"text": "a" * 30000}).json()
    assert client.delete(f"/api/cvs/{cv['id']}", headers=headers()).status_code == 200
    assert not app.state.storage.objects


def test_apply_analyze_permissions_cache_and_revision(client, app, job, cv, job_body):
    application = apply(client, job, cv)
    assert process(app)
    result = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()
    assert result["counts"]["completed"] == 1
    assert result["items"][0]["recommendation"] == "interview"
    assert result["items"][0]["candidateName"] == "Ứng viên thử"
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers("recruiter")).status_code == 200
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers("other-recruiter")).status_code == 403
    assert client.delete(f"/api/cvs/{cv['id']}", headers=headers()).status_code == 409
    client.post(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter"), json={"applicationIds": []})
    assert not process(app)
    assert app.state.analyzer.analyze.await_count == 1
    changed = {**job_body, "requirements": ["React, TypeScript, accessibility"]}
    assert client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json=changed).json()["revision"] == 2
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["total"] == 0
    assert client.get("/api/me/applications", headers=headers()).json()["items"][0]["analysis"]["stale"]
    client.post(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter"), json={"applicationIds": [application['id']]})
    assert process(app)
    assert app.state.analyzer.analyze.await_count == 2
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]["revision"] == 2


def test_manual_review_status_and_closed_job(client, app, job, cv):
    application = apply(client, job, cv, ai=False)
    assert not process(app)
    result = client.post(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter"), json={})
    assert result.json()["skipped"] == 1
    assert client.patch(f"/api/applications/{application['id']}/status", headers=headers("other-recruiter"), json={"status": "rejected"}).status_code == 403
    assert client.patch(f"/api/applications/{application['id']}/status", headers=headers("recruiter"), json={"status": "shortlisted"}).status_code == 200
    assert client.get("/api/me/applications", headers=headers()).json()["items"][0]["status"] == "shortlisted"
    assert client.get("/api/me/applications", headers=headers("other")).json()["total"] == 0
    assert client.post(f"/api/jobs/{job['id']}/close", headers=headers("recruiter")).status_code == 200
    assert client.get("/api/jobs").json()["total"] == 0
    assert client.post(f"/api/jobs/{job['id']}/applications", headers=headers(), json={"cvId": cv['id'], "agreed": True}).status_code == 409


def test_candidate_can_submit_multiple_and_identical_cvs_to_same_job(client, app, job, cv):
    first = apply(client, job, cv)
    assert process(app)
    assert app.state.analyzer.analyze.await_count == 1

    second = apply(client, job, cv)
    assert second["id"] != first["id"]
    assert second["analysis"]["status"] == "completed"
    assert not process(app) and app.state.analyzer.analyze.await_count == 1

    duplicate_upload = client.post("/api/cvs", files={"file": ("candidate-copy.docx", docx_bytes())}, headers=headers())
    assert duplicate_upload.status_code == 201, duplicate_upload.text
    third = apply(client, job, duplicate_upload.json())
    assert third["id"] not in {first["id"], second["id"]}
    assert third["analysis"]["status"] == "completed"
    assert app.state.analyzer.analyze.await_count == 1

    assert client.get("/api/me/applications", headers=headers()).json()["total"] == 3
    assert client.get(f"/api/jobs/{job['id']}/applications", headers=headers("recruiter")).json()["total"] == 3
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["total"] == 3


def test_candidate_decision_notifications(client, job, cv):
    application = apply(client, job, cv, ai=False)
    inbox = "/api/me/notifications"
    status_url = f"/api/applications/{application['id']}/status"
    history = f"/api/me/applications?applicationId={application['id']}"
    assert client.get(inbox, headers=headers()).json()["unreadCount"] == 0
    for status in ("hired", "hired", "rejected"):
        assert client.patch(status_url, headers=headers("recruiter"), json={"status": status}).status_code == 200
    result = client.get(inbox + "?pageSize=1", headers=headers()).json()
    assert result["unreadCount"] == result["total"] == 2
    newest = result["items"][0]
    assert (newest["applicationId"], newest["jobTitle"], newest["status"]) == (application["id"], job["title"], "rejected")
    assert client.get(inbox + "?pageSize=1&page=2", headers=headers()).json()["items"][0]["status"] == "hired"
    assert set(client.get(history, headers=headers()).json()["items"][0]["reachedStatuses"]) == {"received", "hired", "rejected"}
    assert client.get(history, headers=headers("other")).json()["total"] == 0
    assert client.get(inbox, headers=headers("other")).json()["total"] == 0
    read_url = f"{inbox}/{newest['id']}/read"
    assert client.put(read_url, headers=headers("other")).status_code == 404
    for _ in range(2):
        assert client.put(read_url, headers=headers()).status_code == 200
    result = client.get(inbox, headers=headers()).json()
    assert result["unreadCount"] == 1 and result["items"][0]["readAt"]


def test_batch_partial_failure_and_identical_cvs(client, app, job):
    files = [("files", ("good.docx", docx_bytes())), ("files", ("bad.doc", b"not a docx")), ("files", ("corrupt.pdf", b"broken"))]
    endpoint = f"/api/jobs/{job['id']}/cv-imports"
    assert client.post(endpoint, headers=headers("recruiter"), files=files).status_code == 422
    response = client.post(endpoint, headers=headers("recruiter"), data={"authorized": "true"}, files=files)
    assert response.status_code == 201, response.text
    assert response.json()["accepted"] == 1
    assert len(response.json()["items"]) == 3
    assert len(app.state.storage.objects) == 1
    assert process(app)
    identical = client.post(endpoint, headers=headers("recruiter"), data={"authorized": "true"}, files=[("files", ("again.docx", docx_bytes()))])
    assert identical.status_code == 201, identical.text
    assert identical.json()["accepted"] == 1
    assert identical.json()["items"][0]["application"]["analysis"]["status"] == "completed"
    assert len(app.state.storage.objects) == 2

    same_batch = client.post(
        endpoint,
        headers=headers("recruiter"),
        data={"authorized": "true"},
        files=[("files", ("copy1.docx", docx_bytes())), ("files", ("copy2.docx", docx_bytes()))],
    )
    assert same_batch.status_code == 201, same_batch.text
    assert same_batch.json()["accepted"] == 2
    assert same_batch.json()["total"] == 2
    assert len(app.state.storage.objects) == 4
    batch_ids = [item["application"]["id"] for item in same_batch.json()["items"]]
    assert len(set(batch_ids)) == 2


def test_recruiter_import_text_cv(client, app, job):
    endpoint = f"/api/jobs/{job['id']}/cv-imports/text"
    body = {"name": "Ứng viên A", "text": "React developer with TypeScript experience and frontend projects.", "authorized": True}
    assert client.post(endpoint, headers=headers(), json=body).status_code == 403
    assert client.post(endpoint, headers=headers("other-recruiter"), json=body).status_code == 403
    assert client.post(endpoint, headers=headers("recruiter"), json={**body, "authorized": False}).status_code == 422
    response = client.post(endpoint, headers=headers("recruiter"), json=body)
    assert response.status_code == 201, response.text
    application = response.json()
    assert application["candidateName"] == body["name"]
    assert application["analysis"]["status"] == "pending"
    download = f"/api/cvs/{application['cv']['id']}/download"
    assert client.get(download, headers=headers("other-recruiter")).status_code == 403
    assert client.get(download, headers=headers("recruiter")).text == body["text"]
    assert process(app)
    analyses = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()
    assert analyses["items"][0]["result"]["requirementMatches"][0]["evidence"] == [body["text"]]
    second = client.post(endpoint, headers=headers("recruiter"), json=body)
    assert second.status_code == 201, second.text
    second_app = second.json()
    assert second_app["id"] != application["id"]
    assert second_app["analysis"]["status"] == "completed"
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["total"] == 2
    assert not app.state.storage.objects


@pytest.mark.parametrize("name,content,status", [("bad.doc", b"x", 422), ("bad.pdf", b"fake", 422), ("empty.docx", b"", 413), ("big.pdf", b"x" * (5 * 1024 * 1024 + 1), 413), ("long.docx", docx_bytes("x" * 30001), 422)])
def test_reject_invalid_files(client, app, name, content, status):
    response = client.post("/api/cvs", headers=headers(), files={"file": (name, content)})
    assert response.status_code == status, response.text
    assert not app.state.storage.objects


def test_scan_and_encrypted_pdf():
    for encrypted in (False, True):
        writer = PdfWriter(); writer.add_blank_page(width=200, height=200)
        if encrypted:
            writer.encrypt("secret")
        output = io.BytesIO(); writer.write(output)
        with pytest.raises(HTTPException) as error:
            extract_text(output.getvalue(), "test.pdf")
        assert error.value.status_code == 422


def test_valid_pdf_extraction_and_page_limit(client):
    from reportlab.pdfgen import canvas
    output = io.BytesIO()
    pdf = canvas.Canvas(output)
    pdf.drawString(40, 700, "Synthetic React developer with TypeScript and frontend component testing experience.")
    pdf.save()
    response = client.post("/api/cvs", headers=headers(), files={"file": ("valid.pdf", output.getvalue())})
    assert response.status_code == 201, response.text
    writer = PdfWriter()
    for _ in range(51):
        writer.add_blank_page(width=200, height=200)
    output = io.BytesIO(); writer.write(output)
    with pytest.raises(HTTPException) as error:
        extract_text(output.getvalue(), "many.pdf")
    assert error.value.status_code == 422


def test_save_and_delete_unlinked_cv(client, job, cv, app):
    endpoint = f"/api/me/saved-jobs/{job['id']}"
    assert client.put(endpoint, headers=headers()).status_code == 200
    assert client.put(endpoint, headers=headers()).status_code == 200
    assert client.get("/api/me/saved-jobs", headers=headers()).json()["total"] == 1
    assert client.get(endpoint, headers=headers()).json()["saved"]
    assert client.get(endpoint, headers=headers("other")).json()["saved"] is False
    client.delete(endpoint, headers=headers())
    assert client.get("/api/me/saved-jobs", headers=headers()).json()["total"] == 0
    assert client.delete(f"/api/cvs/{cv['id']}", headers=headers()).status_code == 200
    assert not app.state.storage.objects


def test_bad_weights_and_analysis_ids(client, job, job_body):
    job_body["weights"]["skills"] = 99
    assert client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json=job_body).status_code == 422
    assert client.post(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter"), json={"applicationIds": ["foreign"]}).status_code == 404


def test_recover_running_and_csv(client, app, job, cv):
    apply(client, job, cv)
    with app.state.sessions() as db:
        db.scalar(select(Analysis)).status = "running"
        db.commit()
    worker = AnalysisWorker(app.state.sessions, app.state.analyzer, app.state.settings)
    worker.recover()
    assert process(app)
    export = client.get(f"/api/jobs/{job['id']}/results.csv", headers=headers("recruiter"))
    assert export.status_code == 200 and "Đề xuất phỏng vấn" in export.text
    assert client.get(f"/api/jobs/{job['id']}/results.csv", headers=headers("other-recruiter")).status_code == 403



def test_recruiter_inbox_application_analysis_and_permissions(client, app, job, cv):
    application = apply(client, job, cv)
    inbox = "/api/me/notifications"
    recruiter_headers = headers("recruiter")
    first = client.get(inbox, headers=recruiter_headers).json()
    assert first["unreadCount"] == 1
    notice = first["items"][0]
    assert notice["kind"] == "application_received"
    assert notice["jobId"] == job["id"] and notice["applicationId"] == application["id"]
    assert client.get(inbox, headers=headers("other-recruiter")).json()["total"] == 0
    assert client.put(f"{inbox}/{notice['id']}/read", headers=headers("other-recruiter")).status_code == 404
    assert client.get(f"/api/me/jobs/{job['id']}", headers=headers("other-recruiter")).status_code == 403
    target = f"/api/jobs/{job['id']}/applications?applicationId={application['id']}"
    assert client.get(target, headers=recruiter_headers).json()["items"][0]["id"] == application["id"]
    assert client.get(target, headers=headers("other-recruiter")).status_code == 403
    assert client.put(f"{inbox}/{notice['id']}/read", headers=recruiter_headers).status_code == 200
    assert client.get(inbox, headers=recruiter_headers).json()["unreadCount"] == 0
    rejected = client.post(f"/api/jobs/{job['id']}/applications", headers=headers(),
                           json={"cvId": cv["id"], "agreed": False, "aiConsent": True})
    assert rejected.status_code == 422
    assert client.get(inbox, headers=recruiter_headers).json()["total"] == 1
    assert process(app)
    result = client.get(inbox, headers=recruiter_headers).json()
    assert result["total"] == 2 and result["items"][0]["kind"] == "analysis_completed"
    assert not process(app)
    assert client.get(inbox, headers=recruiter_headers).json()["total"] == 2


def test_recruiter_inbox_ai_failure_and_retry(client, app, job, cv):
    original_analyzer = app.state.analyzer
    class Failure:
        async def analyze(self, text, snapshot, model):
            raise ValueError("synthetic failure")
    app.state.analyzer = Failure()
    application = apply(client, job, cv)
    assert process(app)
    inbox = "/api/me/notifications"
    assert client.get(inbox, headers=headers("recruiter")).json()["items"][0]["kind"] == "analysis_failed"
    result = client.get(f"/api/jobs/{job['id']}/analyses?bucket=processing", headers=headers("recruiter")).json()
    item = result["items"][0]
    assert item["manualReview"]["message"] and item["criteria"]
    assert item["result"] is None and item["recommendation"] is None and item["screeningSummary"] is None
    assert sum(result["recommendationCounts"].values()) == 0
    with app.state.sessions() as db:
        assert db.get(Analysis, item["id"]).score is None
    candidate_item = client.get("/api/me/applications", headers=headers()).json()["items"][0]
    assert candidate_item["analysis"]["manualReview"] == item["manualReview"]
    assert candidate_item["status"] == application["status"]
    assert client.get(f"/api/cvs/{cv['id']}/download", headers=headers("recruiter")).is_success
    export = client.get(f"/api/jobs/{job['id']}/results.csv", headers=headers("recruiter"))
    assert "Cần xem thủ công" in export.text
    app.state.analyzer = original_analyzer
    client.post(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter"),
                json={"applicationIds": [application["id"]]})
    assert process(app)
    kinds = [item["kind"] for item in client.get(inbox, headers=headers("recruiter")).json()["items"]]
    assert kinds == ["analysis_completed", "analysis_failed", "application_received"]


@pytest.mark.parametrize("failure", ["invalid_json", "missing_criteria"])
@pytest.mark.parametrize("repair_succeeds", [False, True])
def test_invalid_ai_response_retries_then_finishes_with_verified_or_manual_outcome(
    client, app, job, cv, monkeypatch, failure, repair_succeeds,
):
    analyzer = GeminiAnalyzer(app.state.settings)
    requests = []

    async def generate(model, instruction, data, result_type):
        requests.append(instruction)
        result = await fake_analysis(data["cv"], data["job"], model)
        if len(requests) == 2 and repair_succeeds:
            return result
        if failure == "invalid_json":
            raise InvalidAIOutput("Invalid JSON", "{not JSON}")
        result.requirementMatches.pop()
        return result

    monkeypatch.setattr(analyzer, "_generate_json", generate)
    app.state.analyzer = analyzer
    apply(client, job, cv)
    assert process(app)
    assert len(requests) == 2 and "không trùng hoặc thiếu" in requests[1]
    item = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    if repair_succeeds:
        assert item["status"] == "completed" and item["manualReview"] is None
        assert len(item["result"]["requirementMatches"]) == len(item["criteria"])
    else:
        assert item["status"] == "failed" and item["manualReview"] is not None
        assert item["result"] is None and item["recommendation"] is None


def test_cached_analysis_creates_recruiter_notice(client, app, job, cv):
    apply(client, job, cv)
    assert process(app)
    other_cv = client.post("/api/cvs", files={"file": ("candidate.docx", docx_bytes())},
                           headers=headers("other")).json()
    response = client.post(f"/api/jobs/{job['id']}/applications", headers=headers("other"),
                           json={"cvId": other_cv["id"], "agreed": True, "aiConsent": True})
    assert response.status_code == 201 and response.json()["analysis"]["status"] == "completed"
    recent = client.get("/api/me/notifications", headers=headers("recruiter")).json()["items"][:2]
    assert {item["kind"] for item in recent} == {"application_received", "analysis_completed"}


def test_candidate_withdraw_application_cascades_and_frees_cv(client, app, job, cv):
    application = apply(client, job, cv)
    assert process(app)
    analysis_id = application["analysis"]["id"]

    assert client.patch(f"/api/applications/{application['id']}/status", headers=headers("recruiter"),
                        json={"status": "reviewing"}).status_code == 200
    assert client.put(f"/api/analyses/{analysis_id}/review", headers=headers("recruiter"),
                      json={"verdict": "agree", "humanRecommendation": "interview",
                            "note": "Ứng viên có kinh nghiệm React phù hợp với yêu cầu."}).status_code == 200

    assert client.delete(f"/api/applications/{application['id']}", headers=headers("recruiter")).status_code == 403
    assert client.delete(f"/api/applications/{application['id']}", headers=headers("other")).status_code == 403
    assert client.delete("/api/applications/missing", headers=headers()).status_code == 404

    withdrawn = client.delete(f"/api/applications/{application['id']}", headers=headers())
    assert withdrawn.status_code == 200
    assert withdrawn.json() == {"withdrawn": True, "id": application["id"]}

    assert client.get("/api/me/applications", headers=headers()).json()["total"] == 0
    assert client.get(f"/api/jobs/{job['id']}/applications", headers=headers("recruiter")).json()["total"] == 0
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["total"] == 0
    assert client.get("/api/me/notifications", headers=headers()).json()["total"] == 0
    assert client.get("/api/me/notifications", headers=headers("recruiter")).json()["total"] == 0
    assert client.delete(f"/api/cvs/{cv['id']}", headers=headers()).status_code == 200
