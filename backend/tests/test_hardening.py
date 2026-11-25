import asyncio
import json
from dataclasses import replace
from datetime import datetime, timezone

import httpx
import pytest
from pydantic import ValidationError
from sqlalchemy import select

from backend.ai import (AnalysisFailure, AnalysisWorker, PROMPT_VERSION, InvalidAIOutput,
                        make_analyzer, redact_contacts, reserve_ai_request)
from backend.models import AIUsage, Analysis
from backend.schemas import AIResult
from .conftest import headers
from .test_nine_router import mock_transport, result_data, router_settings
from .test_workflows import apply, process


def test_redaction_keeps_experience_and_hides_contacts():
    value = redact_contacts("Engineer 2019 - 2024; 2024–2026. Mail dev@example.com; phone +84 912 345 678 or 0912345678.")
    assert "2019 - 2024" in value and "2024–2026" in value
    assert "dev@example.com" not in value and "912" not in value
    assert value.count("[điện thoại]") == 2


@pytest.mark.parametrize("status", [True, 100, "passed", None])
def test_ai_rejects_invalid_requirement_status(status):
    payload = result_data().model_dump()
    payload["requirementMatches"][0]["status"] = status
    with pytest.raises(ValidationError):
        AIResult.model_validate(payload)


@pytest.mark.parametrize("change", ["extra", "empty_summary", "empty_evidence", "long_skill"])
def test_ai_rejects_unexpected_and_unbounded_text(change):
    payload = result_data().model_dump()
    if change == "extra":
        payload["requirementMatches"][0]["hire"] = True
    elif change == "empty_summary":
        payload["summary"] = "   "
    elif change == "empty_evidence":
        payload["requirementMatches"][0]["evidence"] = ["   "]
    else:
        payload["extractedSkills"] = ["x" * 121]
    with pytest.raises(ValidationError):
        AIResult.model_validate(payload)


def test_daily_budget_is_shared_with_operational_tools(client, app):
    settings = replace(app.state.settings, ai_daily_limit=1)
    reserve_ai_request(app.state.sessions, settings)
    with pytest.raises(AnalysisFailure):
        AnalysisWorker(app.state.sessions, app.state.analyzer, settings).reserve_request()
    day = datetime.now(timezone.utc).date().isoformat()
    with app.state.sessions() as db:
        assert db.get(AIUsage, day).requests == 1
    assert client.get("/api/me/ai-status").status_code == 401
    assert client.get("/api/me/ai-status", headers=headers()).status_code == 403
    status = client.get("/api/me/ai-status", headers=headers("recruiter")).json()
    assert status["used"] == 1 and status["timezone"] == "UTC"
    assert status["enabled"] is False


def test_router_fallback_reserves_another_request(monkeypatch):
    requests, reserved = [], []
    def handler(request):
        requests.append(request)
        if len(requests) == 1:
            return httpx.Response(400, json={"error": {"message": "json_schema response_format not supported"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": result_data().model_dump_json()}}]})
    mock_transport(monkeypatch, handler)
    analyzer = make_analyzer(router_settings(), lambda: reserved.append(True))
    asyncio.run(analyzer.analyze("Fictional CV", {}, "HR-TECH"))
    assert len(requests) == 2 and len(reserved) == 1


def test_prompt_change_does_not_execute_old_task_under_new_prompt(client, app, job, cv):
    apply(client, job, cv)
    with app.state.sessions() as db:
        db.scalar(select(Analysis)).prompt_version = "cv-match-v1"
        db.commit()
    assert not process(app)
    old = client.get("/api/me/applications", headers=headers()).json()["items"][0]["analysis"]
    assert old["stale"]
    # A real v1 cache key differs; this synthetic row deliberately kept the current key.
    with app.state.sessions() as db:
        db.scalar(select(Analysis)).cache_key = "old-version-key"
        db.commit()
    client.post(f"/api/jobs/{job['id']}/analyses", json={}, headers=headers("recruiter"))
    assert process(app)
    with app.state.sessions() as db:
        assert db.scalar(select(Analysis).where(Analysis.status == "completed")).prompt_version == PROMPT_VERSION


def test_failed_debug_output_does_not_return_configured_secrets(client, app, job, cv):
    apply(client, job, cv)
    class Invalid:
        async def analyze(self, *args):
            raise InvalidAIOutput("bad JSON", "server-secret dev@example.com 0912345678")
    worker = AnalysisWorker(app.state.sessions, Invalid(), replace(app.state.settings, gemini_api_key="server-secret"))
    asyncio.run(worker.run_once())
    debug = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]["debugOutput"]
    assert "server-secret" not in debug and "dev@example.com" not in debug and "0912345678" not in debug


@pytest.mark.parametrize("body", [{}, {"id": "valid", "email": None}, ["unexpected"]])
def test_malformed_auth_service_response_fails_closed(client, app, monkeypatch, body):
    app.dependency_overrides.clear()
    app.state.settings = replace(app.state.settings, supabase_url="https://auth.invalid", supabase_anon_key="public")
    monkeypatch.setattr(app.state.service_http, "get", lambda *args, **kwargs: httpx.Response(200, json=body))
    assert client.get("/api/me", headers=headers()).status_code == 503


def test_evaluation_stops_on_auth_failure_and_records_unattempted_cases(app, tmp_path, monkeypatch):
    import backend.evaluate as evaluation
    calls = []
    class Unauthorized:
        async def analyze(self, *args):
            calls.append(args)
            response = httpx.Response(401, request=httpx.Request("POST", "https://ai.invalid"))
            raise httpx.HTTPStatusError("private provider error", request=response.request, response=response)
    monkeypatch.setattr(evaluation, "ROOT", tmp_path)
    monkeypatch.setattr(evaluation, "Settings", lambda: replace(app.state.settings, gemini_api_key="test-only"))
    monkeypatch.setattr(evaluation, "make_database", lambda url: (app.state.engine, app.state.sessions))
    monkeypatch.setattr(evaluation, "make_analyzer", lambda *args: Unauthorized())
    asyncio.run(evaluation.evaluate())
    report = json.loads((tmp_path / "artifacts" / "evaluation.json").read_text(encoding="utf-8"))
    assert len(calls) == 1
    assert len(report["records"]) == 15
    assert sum(row.get("skipped", False) for row in report["records"]) == 14
    assert report["metrics"]["coverage"] == 0 and report["metrics"]["targetMet"] is False


def test_evaluation_cannot_pass_duplicate_or_single_job_cohorts():
    from backend.evaluate import metrics
    duplicate = [{"job": str(job), "cv": "same", "expectedRank": rank, "score": 100 - rank * 20}
                 for job in range(3) for rank in (1, 1, 2, 3, 4)]
    assert not metrics(duplicate)["targetMet"]
    single_job = [{"job": "one", "expectedRank": rank, "score": 100 - rank} for rank in range(15)]
    assert not metrics(single_job)["targetMet"]
