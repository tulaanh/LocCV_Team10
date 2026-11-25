import asyncio
import copy
import csv
import json

import pytest
from pydantic import ValidationError

from backend.ai import PROMPT_VERSION, validate_evidence, weighted_score
from backend.benchmark import agreement, fingerprint, prepare, read_labels, read_pack, report, write_labels
from backend.rubric import SCORING_VERSION
from backend.schemas import AIResult, JobInput, RequirementMatch
from .conftest import headers
from .test_nine_router import result_data
from .test_workflows import apply, process


def rubric():
    return [{"id": "react", "text": "React thực tế", "category": "skills", "importance": "required", "weight": 60,
             "full": "Có công việc phát triển ứng dụng React cụ thể.", "partial": "Chỉ liệt kê kiến thức React, chưa có sản phẩm."},
            {"id": "years", "text": "Ít nhất hai năm kinh nghiệm", "category": "experience", "importance": "required", "weight": 40,
             "full": "Ghi rõ hai năm kinh nghiệm phát triển React trở lên.", "partial": "Có kinh nghiệm React nhưng dưới hai năm."}]


def matched(status="partial"):
    result = result_data()
    result.requirementMatches = [RequirementMatch(requirementId="react", status="met", evidence=["Built React apps"], explanation="Relevant work.", missing=[]),
                                RequirementMatch(requirementId="years", status=status, evidence=["one year"] if status != "not_evidenced" else [], explanation="Needs verification.", missing=["Verify two years."])]
    return result


def test_rubric_scoring_overrides_model_scores_and_group_weights():
    result = matched()
    result.skills.score = 1
    validate_evidence(result, "Built React apps for one year", {"rubric": rubric()})
    assert result.skills.score == 100 and result.experience.score == 50 and result.projects.score == 0
    assert weighted_score(result, {"skills": 0, "experience": 0, "projects": 100}, rubric()) == 80


@pytest.mark.parametrize("change", ["missing_id", "duplicate", "invented_id", "fake_quote", "missing_quote", "missing_followup", "unknown_with_quote"])
def test_requirement_validation_fails_closed(change):
    result = matched()
    if change == "missing_id": result.requirementMatches.pop()
    if change == "duplicate": result.requirementMatches.append(result.requirementMatches[0])
    if change == "invented_id": result.requirementMatches[0].requirementId = "invented"
    if change == "fake_quote": result.requirementMatches[0].evidence = ["Does not exist"]
    if change == "missing_quote": result.requirementMatches[0].evidence = []
    if change == "missing_followup": result.requirementMatches[1].missing = []
    if change == "unknown_with_quote": result.requirementMatches[1].status = "not_evidenced"
    with pytest.raises(ValueError): validate_evidence(result, "Built React apps for one year", {"rubric": rubric()})


def test_unknown_and_contradicted_are_distinct_but_both_zero():
    for status in ("not_evidenced", "contradicted"):
        result = validate_evidence(matched(status), "Built React apps for one year", {"rubric": rubric()})
        assert weighted_score(result, {}, rubric()) == 60


@pytest.mark.parametrize("change", ["unconfirmed", "weight", "duplicate", "no_rules", "boolean_weight"])
def test_job_rejects_invalid_rubric(job_body, change):
    body = {**job_body, "rubric": rubric(), "rubricConfirmed": True}
    if change == "unconfirmed": body["rubricConfirmed"] = False
    if change == "weight": body["rubric"][0]["weight"] = 20
    if change == "duplicate": body["rubric"][1]["id"] = "react"
    if change == "no_rules": body["rubric"][0]["full"] = " "
    if change == "boolean_weight": body["rubric"][0]["weight"] = True
    with pytest.raises(ValidationError): JobInput.model_validate(body)


def test_job_rubric_worker_snapshot_revision_and_permissions(client, app, job, cv, job_body):
    body = {**job_body, "rubric": rubric(), "rubricConfirmed": True}
    response = client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json=body)
    assert response.status_code == 200 and response.json()["revision"] == 2
    application = apply(client, job, cv)
    assert process(app)
    row = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    assert row["score"] == 100 and len(row["result"]["requirementMatches"]) == 2
    assert row["rubric"] == rubric() and row["promptVersion"] == PROMPT_VERSION
    proof = client.get(f"/api/analyses/{row['id']}/verification", headers=headers("recruiter")).json()
    assert proof["snapshot"]["rubric"] == rubric()
    body["rubric"][0]["full"] += " Cần xác minh sản phẩm."
    assert client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json=body).json()["revision"] == 3
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["total"] == 0
    assert client.get(f"/api/analyses/{row['id']}/verification", headers=headers("recruiter")).json()["snapshot"] == proof["snapshot"]


def test_worker_rejects_legacy_response_for_rubric_job(client, app, job, cv, job_body):
    client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json={**job_body, "rubric": rubric(), "rubricConfirmed": True})
    apply(client, job, cv)
    class Legacy:
        async def analyze(self, *args): return result_data()
    app.state.analyzer = Legacy()
    assert process(app)
    row = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    assert row["status"] == "failed" and row["score"] is None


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
    assert metrics["meanAbsoluteScoreError"] is None and metrics["complete"] is False
    with pytest.raises(ValueError): prepare(tmp_path)


def test_benchmark_report_missing_predictions_wrong_labels_and_fingerprint(tmp_path):
    case = {"id": "one", "split": "test", "job": "frontend", "cvText": "Built React apps for one year", "snapshot": {"rubric": rubric(), "weights": {}}}
    labels = {("one", "react"): {"status": "met"}, ("one", "years"): {"status": "met"}}
    result = matched().model_dump()
    predictions = {"providerIdentity": "test-model", "promptVersion": PROMPT_VERSION, "scoringVersion": SCORING_VERSION,
                   "records": [{"caseId": "one", "cacheKey": fingerprint(case, "test-model"), "result": result}]}
    metrics = report([case], labels, predictions, "test")
    assert metrics["accuracyOnCompared"] == .5 and metrics["meanAbsoluteScoreError"] == 20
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
    case = {"id": "case", "split": "dev", "cvText": "Built React apps for one year", "snapshot": {"rubric": rubric(), "weights": {}}}
    output = tmp_path / "predictions.json"
    asyncio.run(benchmark.run([case], output, "dev"))
    first = json.loads(output.read_text(encoding="utf-8"))
    assert first["records"][0]["score"] == 100 and app.state.analyzer.calls == 1
    asyncio.run(benchmark.run([case], output, "dev"))
    second = json.loads(output.read_text(encoding="utf-8"))
    assert second["records"][0]["cached"] and app.state.analyzer.calls == 1
