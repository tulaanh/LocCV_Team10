import asyncio
import json
import unicodedata
from dataclasses import replace

import httpx
import pytest
from sqlalchemy import select

import backend.benchmark as benchmark
from backend.ai import (
    AnalysisWorker,
    aggregate_results,
    cache_key,
    make_analyzer,
    normalize_cv_text,
    redact_contacts,
    strict_result_schema,
    validate_evidence,
)
from backend.config import Settings
from backend.models import Analysis, CV, Job
from backend.rubric import evaluate_screening
from backend.schemas import AIResult, RequirementMatch
from .test_nine_router import mock_transport, result_data, router_settings
from .test_rubric import matched, rubric
from .test_workflows import apply


def test_schema_orders_evidence_before_status_and_summary():
    for schema in (AIResult.model_json_schema(), strict_result_schema()):
        top_keys = list(schema["properties"])
        assert top_keys.index("extractedSkills") < top_keys.index("summary")
        assert top_keys.index("requirementMatches") < top_keys.index("summary")

        match_keys = list(schema["$defs"]["RequirementMatch"]["properties"])
        assert match_keys.index("evidence") < match_keys.index("status")
        assert match_keys.index("missing") < match_keys.index("status")
        assert match_keys.index("explanation") < match_keys.index("status")


def test_settings_validate_temperature_and_consensus_runs():
    Settings(ai_temperature=0, ai_consensus_runs=1).validate()
    Settings(ai_temperature=2, ai_consensus_runs=5).validate()
    for bad in (
        {"ai_temperature": -0.1},
        {"ai_temperature": 2.1},
        {"ai_temperature": float("nan")},
        {"ai_consensus_runs": 0},
        {"ai_consensus_runs": 6},
        {"ai_consensus_runs": True},
    ):
        with pytest.raises(RuntimeError, match="Invalid AI limits"):
            Settings(**bad).validate()


def test_router_strips_unsupported_seed_and_temperature_preserving_schema(monkeypatch):
    payloads, reserved = [], []

    def handler(request):
        body = json.loads(request.content)
        payloads.append(body)
        if len(payloads) == 1:
            return httpx.Response(400, json={"error": {"message": "Unknown parameter: 'seed'"}})
        if len(payloads) == 2:
            return httpx.Response(422, json={"error": {"message": "temperature is not supported for this model"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": result_data().model_dump_json()}}]})

    mock_transport(monkeypatch, handler)
    analyzer = make_analyzer(router_settings(), lambda: reserved.append(True))
    result = asyncio.run(analyzer.analyze("Synthetic CV", {}, "HR-TECH"))
    assert result == result_data()
    assert len(payloads) == 3 and len(reserved) == 2
    assert "seed" in payloads[0] and "temperature" in payloads[0]
    assert "seed" not in payloads[1] and "temperature" in payloads[1]
    assert "seed" not in payloads[2] and "temperature" not in payloads[2]
    assert payloads[2]["response_format"]["type"] == "json_schema"


def test_router_does_not_retry_unrelated_400(monkeypatch):
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(400, json={"error": {"message": "bad request syntax"}})

    mock_transport(monkeypatch, handler)
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(make_analyzer(router_settings()).analyze("Synthetic CV", {}, "HR-TECH"))
    assert len(calls) == 1


def test_unicode_nfd_nfc_normalization_in_redaction_and_evidence():
    nfc_text = "Kinh nghiệm lập trình Tiếng Việt 2020 - 2024\r\n\r\n\r\nEmail: dev@example.com  "
    nfd_quote = unicodedata.normalize("NFD", "Kinh nghiệm lập trình Tiếng Việt")
    cleaned = redact_contacts(nfc_text)
    assert cleaned == "Kinh nghiệm lập trình Tiếng Việt 2020 - 2024\n\nEmail: [email]"
    assert normalize_cv_text(unicodedata.normalize("NFD", "Tiếng Việt")) == "Tiếng Việt"

    result = AIResult(
        extractedSkills=["Python"],
        requirementMatches=[
            RequirementMatch(requirementId="REQ-1", evidence=[nfd_quote], missing=[], explanation="Có bằng chứng.", status="met")
        ],
        strengths=["Có kinh nghiệm Tiếng Việt"],
        concerns=[],
        interviewQuestions=[],
        summary="Phù hợp.",
    )
    criteria = [{"id": "REQ-1", "text": "Python", "category": "skills", "importance": "required", "full": "f", "partial": "p"}]
    validate_evidence(result, unicodedata.normalize("NFD", cleaned), {"criteria": criteria})


def test_cache_key_isolates_temperature_and_consensus_runs():
    cv = CV(id="cv1", owner_id="u1", filename="cv.txt", content_hash="abc", text="text")
    job = Job(id="j1", company_id="c1", title="Dev", category="IT", location="HN", salary="10",
              description=["d"], requirements=["r"], skills=["React"], experience="1y",
              weights={"skills": 50, "experience": 30, "projects": 20}, rubric=[], rubric_confirmed=False, revision=1)
    base = cache_key(cv, job, "gemini-3.8-flash", 0.0, 1)
    assert base != cache_key(cv, job, "gemini-3.8-flash", 0.3, 1)
    assert base != cache_key(cv, job, "gemini-3.8-flash", 0.0, 3)


def test_aggregate_results_majority_and_conservative_ties():
    r_met = matched("met")
    r_partial = matched("partial")
    r_unknown = matched("not_evidenced")
    criteria = rubric()

    # Majority vote: [met, met, partial] -> met (interview)
    agg_majority = aggregate_results([r_met, r_met, r_partial], criteria)
    assert [m.status for m in agg_majority.requirementMatches] == ["met", "met"]
    assert evaluate_screening(agg_majority.requirementMatches, criteria)["recommendation"] == "interview"

    # 3-way tie on "years": [not_evidenced, partial, met] -> lower-median partial (clarify)
    agg_tie3 = aggregate_results([r_unknown, r_partial, r_met], criteria)
    assert [m.status for m in agg_tie3.requirementMatches] == ["met", "partial"]
    assert evaluate_screening(agg_tie3.requirementMatches, criteria)["recommendation"] == "clarify"

    # 2-way tie on "years": [partial, met] -> conservative lower-median partial
    agg_tie2 = aggregate_results([r_partial, r_met], criteria)
    assert [m.status for m in agg_tie2.requirementMatches] == ["met", "partial"]


def test_worker_consensus_runs_and_failure_cleanup(client, app, job, cv):
    apply(client, job, cv)
    statuses = ["partial", "met", "met"]

    class NoisyAnalyzer:
        def __init__(self):
            self.calls = 0

        async def analyze(self, text, snapshot, model):
            st = statuses[self.calls]
            self.calls += 1
            criteria = snapshot.get("criteria") or []
            return AIResult(
                extractedSkills=["React"],
                requirementMatches=[
                    RequirementMatch(
                        requirementId=row["id"],
                        evidence=[text.splitlines()[0]],
                        missing=["Cần hỏi thêm"] if st != "met" else [],
                        explanation="ok",
                        status=st,
                    )
                    for row in criteria
                ],
                strengths=["Có kinh nghiệm React"],
                concerns=[],
                interviewQuestions=[],
                summary=f"Run-{self.calls}",
            )

    noisy = NoisyAnalyzer()
    settings = replace(app.state.settings, ai_consensus_runs=3, ai_interval=0)
    worker = AnalysisWorker(app.state.sessions, noisy, settings)
    assert asyncio.run(worker.run_once())
    assert noisy.calls == 3
    with app.state.sessions() as db:
        row = db.scalar(select(Analysis))
        assert row.status == "completed" and row.recommendation == "interview"


def test_worker_consensus_fails_if_any_run_fails(client, app, job, cv):
    apply(client, job, cv)

    class FailOnSecond:
        def __init__(self):
            self.calls = 0

        async def analyze(self, text, snapshot, model):
            self.calls += 1
            if self.calls == 2:
                raise ValueError("bad output")
            criteria = snapshot.get("criteria") or []
            return AIResult(
                extractedSkills=["React"],
                requirementMatches=[
                    RequirementMatch(requirementId=row["id"], evidence=[text.splitlines()[0]], missing=[], explanation="ok", status="met")
                    for row in criteria
                ],
                strengths=["ok"],
                concerns=[],
                interviewQuestions=[],
                summary="ok",
            )

    worker = AnalysisWorker(app.state.sessions, FailOnSecond(), replace(app.state.settings, ai_consensus_runs=3, ai_interval=0))
    assert asyncio.run(worker.run_once())
    with app.state.sessions() as db:
        row = db.scalar(select(Analysis))
        assert row.status == "failed" and row.recommendation is None


def test_benchmark_stability_metrics_and_measure_stability(app, tmp_path, monkeypatch):
    summary = benchmark.stability_metrics([
        {"caseId": "c1", "criteriaIds": ["r1", "r2"], "runs": [
            {"recommendation": "clarify", "statuses": {"r1": "met", "r2": "partial"}},
            {"recommendation": "clarify", "statuses": {"r1": "met", "r2": "partial"}},
        ]},
        {"caseId": "c2", "criteriaIds": ["r1", "r2"], "runs": [
            {"recommendation": "hold", "statuses": {"r1": "met", "r2": "not_evidenced"}},
            {"recommendation": "clarify", "statuses": {"r1": "met", "r2": "partial"}},
        ]},
    ])
    assert summary["casesEvaluated"] == 2
    assert summary["perfectlyStableCases"] == 1
    assert summary["recommendationExactAgreementRate"] == 0.5
    assert summary["requirementExactAgreementRate"] == 0.75

    statuses = ["partial", "met", "partial"]

    class NoisyRubricAnalyzer:
        def __init__(self):
            self.calls = 0

        async def analyze(self, text, snapshot, model):
            st = statuses[self.calls]
            self.calls += 1
            res = matched(st)
            res.requirementMatches[0].evidence = ["Built React apps"]
            if st != "not_evidenced":
                res.requirementMatches[1].evidence = ["one year"]
            res.interviewQuestions = []
            return res

    fake = NoisyRubricAnalyzer()
    settings = replace(app.state.settings, gemini_api_key="test-only", ai_timeout=1, ai_interval=0)
    monkeypatch.setattr(benchmark, "Settings", lambda: settings)
    monkeypatch.setattr(benchmark, "make_database", lambda url: (app.state.engine, app.state.sessions))
    monkeypatch.setattr(benchmark, "make_analyzer", lambda *args: fake)
    case = {"id": "case-1", "split": "dev", "cvText": "Built React apps for one year", "snapshot": {"rubric": rubric(), "criteria": rubric()}}
    out = tmp_path / "stability.json"
    asyncio.run(benchmark.measure_stability([case], out, "dev", runs=3, limit=1))
    report = json.loads(out.read_text(encoding="utf-8"))
    assert fake.calls == 3
    assert report["cases"][0]["runs"][0]["recommendation"] == "clarify"
    assert report["cases"][0]["runs"][1]["recommendation"] == "interview"
    assert report["metrics"]["perfectlyStableCases"] == 0
