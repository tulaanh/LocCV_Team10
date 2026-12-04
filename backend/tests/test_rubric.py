import asyncio
import copy
import json

import pytest
from pydantic import ValidationError

from backend.ai import PROMPT_VERSION, validate_evidence
from backend.benchmark import agreement, fingerprint, prepare, read_labels, read_pack, report, write_labels
from backend.rubric import SCREENING_VERSION, derive_criteria, evaluate_screening
from backend.schemas import AIResult, InterviewQuestion, JobInput, RequirementMatch
from .conftest import headers
from .fakes import result_data
from .test_workflows import apply, process


def rubric():
    return [
        {"id": "react", "text": "React thực tế", "category": "skills", "importance": "required",
         "full": "Có công việc phát triển ứng dụng React cụ thể.", "partial": "Chỉ liệt kê kiến thức React, chưa có sản phẩm."},
        {"id": "years", "text": "Ít nhất hai năm kinh nghiệm", "category": "experience", "importance": "required",
         "full": "Ghi rõ hai năm kinh nghiệm phát triển React trở lên.", "partial": "Có kinh nghiệm React nhưng dưới hai năm."},
    ]


def matched(status="partial"):
    result = result_data()
    result.interviewQuestions = []
    result.requirementMatches = [
        RequirementMatch(requirementId="react", evidence=["Built React apps"], missing=[], explanation="Relevant work.", status="met"),
        RequirementMatch(requirementId="years", evidence=["one year"] if status != "not_evidenced" else [], missing=["Verify two years."], explanation="Needs verification.", status=status),
    ]
    return result


def test_deterministic_screening_classification_and_jd_derivation():
    derived, source = derive_criteria({
        "title": "Frontend React",
        "requirements": ["Có kinh nghiệm làm React", "Thành thạo TypeScript"],
        "experience": "2 năm",
        "skills": ["React", "CSS"],
    })
    assert source == "auto_from_jd"
    assert [c["id"] for c in derived] == ["REQ-1", "REQ-2", "EXP-1", "SKL-1"]
    assert [c["importance"] for c in derived] == ["required", "required", "required", "preferred"]

    criteria = rubric()
    assert evaluate_screening(matched("met").requirementMatches, criteria)["recommendation"] == "interview"
    assert evaluate_screening(matched("partial").requirementMatches, criteria)["recommendation"] == "clarify"
    assert evaluate_screening(matched("contradicted").requirementMatches, criteria)["recommendation"] == "hold"

    # >50% required missing -> hold
    all_missing = [
        RequirementMatch(requirementId="react", evidence=[], missing=["missing"], explanation="m", status="not_evidenced"),
        RequirementMatch(requirementId="years", evidence=[], missing=["missing"], explanation="m", status="not_evidenced"),
    ]
    assert evaluate_screening(all_missing, criteria)["recommendation"] == "hold"


@pytest.mark.parametrize("change", ["missing_id", "duplicate", "invented_id", "fake_quote", "missing_quote", "missing_followup", "unknown_with_quote", "bad_question_id"])
def test_requirement_validation_fails_closed(change):
    result = matched()
    if change == "missing_id": result.requirementMatches.pop()
    if change == "duplicate": result.requirementMatches.append(result.requirementMatches[0])
    if change == "invented_id": result.requirementMatches[0].requirementId = "invented"
    if change == "fake_quote": result.requirementMatches[0].evidence = ["Does not exist"]
    if change == "missing_quote": result.requirementMatches[0].evidence = []
    if change == "missing_followup": result.requirementMatches[1].missing = []
    if change == "unknown_with_quote": result.requirementMatches[1].status = "not_evidenced"
    if change == "bad_question_id":
        result.interviewQuestions = [InterviewQuestion(requirementId="unknown-id", question="Một câu hỏi kiểm tra?", purpose="Mục đích kiểm tra.")]
    with pytest.raises(ValueError):
        validate_evidence(result, "Built React apps for one year", {"criteria": rubric()})


def test_listing_only_caps_derived_skill_without_lowering_project_evidence():
    listing = "Kubernetes, MinIO, Docker."
    project = "Built and deployed a project using Docker."
    source = f"KỸ NĂNG CỐT LÕI\n- {listing}\nKINH NGHIỆM LÀM VIỆC\n- {project}"
    criteria, criteria_source = derive_criteria({"skills": ["Kubernetes", "MinIO", "Docker"]})
    result = result_data()
    result.interviewQuestions = []
    result.requirementMatches = [
        RequirementMatch(requirementId=row["id"], evidence=[quote], missing=[], status="met",
                         explanation="Appears in the candidate's experience.")
        for row, quote in zip(criteria, [listing, listing, project], strict=True)
    ]

    reviewed = validate_evidence(result, source, {"criteria": criteria, "criteriaSource": criteria_source})
    assert [match.status for match in reviewed.requirementMatches] == ["partial", "partial", "met"]
    assert "Kubernetes" in reviewed.requirementMatches[0].missing[0]
    assert "MinIO" in reviewed.summary
    assert reviewed.requirementMatches[2].evidence == [project]
    assert result.requirementMatches[0].status == "met"


@pytest.mark.parametrize("change", ["unconfirmed", "duplicate", "no_rules"])
def test_job_rejects_invalid_rubric(job_body, change):
    body = {**job_body, "rubric": rubric(), "rubricConfirmed": True}
    if change == "unconfirmed": body["rubricConfirmed"] = False
    if change == "duplicate": body["rubric"][1]["id"] = "react"
    if change == "no_rules": body["rubric"][0]["full"] = " "
    with pytest.raises(ValidationError):
        JobInput.model_validate(body)


def test_job_rubric_worker_snapshot_revision_and_permissions(client, app, job, cv, job_body):
    body = {**job_body, "rubric": rubric(), "rubricConfirmed": True}
    response = client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json=body)
    assert response.status_code == 200 and response.json()["revision"] == 2
    apply(client, job, cv)
    assert process(app)
    row = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    assert row["recommendation"] == "interview" and len(row["result"]["requirementMatches"]) == 2
    assert row["rubric"] == rubric() and row["promptVersion"] == PROMPT_VERSION
    proof = client.get(f"/api/analyses/{row['id']}/verification", headers=headers("recruiter")).json()
    assert proof["snapshot"]["criteria"] == rubric()
    body["rubric"][0]["full"] += " Cần xác minh sản phẩm."
    assert client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json=body).json()["revision"] == 3
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["total"] == 0
    assert client.get(f"/api/analyses/{row['id']}/verification", headers=headers("recruiter")).json()["snapshot"] == proof["snapshot"]


def test_worker_rejects_mismatched_criteria_response(client, app, job, cv, job_body):
    client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json={**job_body, "rubric": rubric(), "rubricConfirmed": True})
    apply(client, job, cv)
    class Mismatched:
        async def analyze(self, *args):
            return result_data()  # only has REQ-1, not react/years
    app.state.analyzer = Mismatched()
    assert process(app)
    row = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    assert row["status"] == "failed" and row["recommendation"] is None


def test_blind_label_pack_no_fabricated_labels_and_no_overwrite(tmp_path):
    prepare(tmp_path)
    cases = read_pack(tmp_path / "manifest.json")
    labels = read_labels(tmp_path / "labels-reviewer-A.csv", cases)
    assert len(cases) == 15 and len(labels) == 60
    assert not any(row["status"] for row in labels.values())
    assert all(not case["snapshot"]["rubricConfirmed"] for case in cases)
    with pytest.raises(ValueError): read_pack(tmp_path / "manifest.json", require_confirmed=True)
    assert "expectedRank" not in (tmp_path / "cvs" / "dataset.json").read_text(encoding="utf-8")
    assert agreement(cases, labels, labels)["agreement"] is None
    metrics = report(cases, labels, {"records": []}, "test")
    assert metrics["cases"] == 6 and metrics["coverage"] == 0 and metrics["accuracyOnCompared"] is None
    assert metrics["recommendationAccuracy"] is None and metrics["complete"] is False
    with pytest.raises(ValueError): prepare(tmp_path)


def test_benchmark_report_missing_predictions_wrong_labels_and_fingerprint(tmp_path):
    case = {"id": "one", "split": "test", "job": "frontend", "cvText": "Built React apps for one year", "snapshot": {"rubric": rubric(), "criteria": rubric()}}
    labels = {("one", "react"): {"status": "met"}, ("one", "years"): {"status": "met"}}
    result = matched("partial").model_dump()
    predictions = {"providerIdentity": "test-model", "promptVersion": PROMPT_VERSION, "screeningVersion": SCREENING_VERSION,
                   "records": [{"caseId": "one", "cacheKey": fingerprint(case, "test-model"), "result": result}]}
    metrics = report([case], labels, predictions, "test")
    assert metrics["accuracyOnCompared"] == .5 and metrics["recommendationAccuracy"] == 0.0
    assert metrics["complete"] and len(metrics["mismatches"]) == 1
    changed = copy.deepcopy(case); changed["cvText"] += ". Changed."
    with pytest.raises(ValueError): report([changed], labels, predictions, "test")
    with pytest.raises(ValueError): report([case], labels, {**predictions, "records": predictions["records"] * 2}, "test")


def test_human_labels_reject_duplicates_unknown_ids_and_invented_quotes(tmp_path):
    prepare(tmp_path)
    cases = read_pack(tmp_path / "manifest.json")
    rows = list(read_labels(tmp_path / "labels-reviewer-A.csv", cases).values())
    path = tmp_path / "edited.csv"
    write_labels(path, rows + [rows[0]])
    with pytest.raises(ValueError): read_labels(path, cases)
    rows[0].update(status="met", evidence="invented evidence", note="Human note")
    write_labels(path, rows)
    with pytest.raises(ValueError): read_labels(path, cases)
    rows[0].update(status="not_evidenced", evidence="", note="No supporting evidence in this CV")
    write_labels(path, rows)
    assert read_labels(path, cases)[(rows[0]["caseId"], rows[0]["requirementId"])]["status"] == "not_evidenced"


def test_benchmark_run_validates_cache_and_preserves_shared_budget(app, tmp_path, monkeypatch):
    import backend.benchmark as benchmark
    from dataclasses import replace
    settings = replace(app.state.settings, gemini_api_key="test-only", ai_timeout=1)
    monkeypatch.setattr(benchmark, "Settings", lambda: settings)
    monkeypatch.setattr(benchmark, "make_database", lambda url: (app.state.engine, app.state.sessions))
    monkeypatch.setattr(benchmark, "make_analyzer", lambda *args: app.state.analyzer)
    case = {"id": "case", "split": "dev", "cvText": "Built React apps for one year", "snapshot": {"rubric": rubric(), "criteria": rubric()}}
    output = tmp_path / "predictions.json"
    asyncio.run(benchmark.run([case], output, "dev"))
    first = json.loads(output.read_text(encoding="utf-8"))
    assert first["records"][0]["recommendation"] == "interview" and app.state.analyzer.analyze.await_count == 1
    asyncio.run(benchmark.run([case], output, "dev"))
    second = json.loads(output.read_text(encoding="utf-8"))
    assert second["records"][0]["cached"] and app.state.analyzer.analyze.await_count == 1
