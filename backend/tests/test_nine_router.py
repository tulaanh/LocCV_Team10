import asyncio
import json
from dataclasses import replace

import httpx
import pytest

from backend.ai import NineRouterAnalyzer, make_analyzer, safe_error
from backend.config import Settings
from backend.models import Analysis
from backend.presenters import analysis_data
from backend.schemas import AIResult, InterviewQuestion, RequirementMatch
from .conftest import headers
from .test_workflows import apply


def router_settings(**kwargs):
    kwargs.setdefault("ai_interval", 0)
    return Settings(ai_provider="nine_router", nine_router_base_url="https://router.example.invalid/v1",
                    nine_router_api_key="test-server-secret", nine_router_model="HR-TECH", **kwargs)


def result_data():
    return AIResult(
        extractedSkills=[],
        requirementMatches=[
            RequirementMatch(
                requirementId="REQ-1",
                evidence=[],
                missing=["Chưa đủ thông tin"],
                explanation="Cần xác minh.",
                status="not_evidenced",
            )
        ],
        strengths=[],
        concerns=["Chưa đủ thông tin"],
        interviewQuestions=[
            InterviewQuestion(
                requirementId="REQ-1",
                question="Bạn có thể chia sẻ thêm kinh nghiệm liên quan?",
                purpose="Xác minh tiêu chí còn thiếu.",
            )
        ],
        summary="Dữ liệu giả lập.",
    )


def mock_transport(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr("backend.ai.httpx.AsyncClient", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))


def test_router_uses_server_key_alias_schema_and_no_redirect(monkeypatch):
    settings = router_settings()
    def handler(request):
        assert str(request.url) == "https://router.example.invalid/v1/chat/completions"
        assert request.headers["Authorization"] == "Bearer test-server-secret"
        body = json.loads(request.content)
        assert body["model"] == "HR-TECH"
        assert body["temperature"] == 0 and body["seed"] == 0
        assert body["stream"] is False and "tools" not in body
        assert body["response_format"]["json_schema"]["schema"]["additionalProperties"] is False
        assert body["response_format"]["json_schema"]["schema"]["$defs"]["RequirementMatch"]["additionalProperties"] is False
        assert "test-server-secret" not in str(body)
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop", "message": {"content": result_data().model_dump_json()}}]})
    mock_transport(monkeypatch, handler)
    assert isinstance(make_analyzer(settings), NineRouterAnalyzer)
    result = asyncio.run(make_analyzer(settings).analyze("Synthetic CV", {"title": "React developer"}, settings.analysis_model))
    assert result == result_data()


def test_explicit_unsupported_schema_uses_validated_json_object(monkeypatch):
    formats = []
    def handler(request):
        body = json.loads(request.content)
        formats.append(body["response_format"]["type"])
        if len(formats) == 1:
            return httpx.Response(400, json={"error": {"message": "response_format json_schema is not supported"}})
        return httpx.Response(200, json={"choices": [{"message": {"content": result_data().model_dump_json()}}]})
    mock_transport(monkeypatch, handler)
    assert asyncio.run(make_analyzer(router_settings()).analyze("Synthetic CV", {}, "HR-TECH")) == result_data()
    assert formats == ["json_schema", "json_object"]


@pytest.mark.parametrize("status", [401, 403, 429, 503])
def test_router_http_errors_are_safe_and_not_format_retried(monkeypatch, status):
    requests = []
    def handler(request):
        requests.append(request)
        return httpx.Response(status, json={"error": {"message": "private CV contents and secret"}})
    mock_transport(monkeypatch, handler)
    with pytest.raises(httpx.HTTPStatusError) as error:
        asyncio.run(make_analyzer(router_settings()).analyze("Synthetic CV", {}, "HR-TECH"))
    assert len(requests) == 1
    assert "private CV" not in safe_error(error.value) and "secret" not in safe_error(error.value)


@pytest.mark.parametrize("body", [{"choices": []}, {"choices": [{"finish_reason": "length", "message": {"content": "{}"}}]}, {"choices": [{"message": {"content": "not JSON"}}]}])
def test_router_rejects_missing_truncated_or_invalid_outputs(monkeypatch, body):
    mock_transport(monkeypatch, lambda request: httpx.Response(200, json=body))
    with pytest.raises(ValueError):
        asyncio.run(make_analyzer(router_settings()).analyze("Synthetic CV", {}, "HR-TECH"))


def test_model_identity_isolates_endpoints_and_direct_gemini():
    settings = router_settings()
    assert settings.analysis_model != replace(settings, nine_router_base_url="https://different.example.invalid/v1").analysis_model
    assert settings.analysis_model != replace(settings, ai_provider="gemini", gemini_model="HR-TECH").analysis_model
    with pytest.raises(RuntimeError, match="HTTPS"):
        replace(settings, nine_router_base_url="http://router.example.invalid/v1").validate()


def test_router_selection_health_and_public_config_do_not_expose_key(client, app):
    app.state.settings = router_settings(database_url=app.state.settings.database_url)
    body = client.get("/api/config").json()
    assert body["aiService"] == "NineRouter"
    assert "test-server-secret" not in json.dumps(body)
    assert "NINE_ROUTER_API_KEY" not in json.dumps(body)


def test_provider_switch_does_not_reuse_or_run_previous_provider_tasks(client, app, job, cv):
    apply(client, job, cv)
    original_settings = app.state.settings
    app.state.settings = replace(original_settings, ai_provider="nine_router", nine_router_base_url="https://router.example.invalid/v1", nine_router_model=original_settings.ai_model)
    endpoint = f"/api/jobs/{job['id']}/analyses"
    assert client.get(endpoint, headers=headers("recruiter")).json()["total"] == 0
    response = client.post(endpoint, headers=headers("recruiter"), json={})
    assert response.status_code == 202
    with app.state.sessions() as db:
        from sqlalchemy import select
        assert len(db.scalars(select(Analysis)).all()) == 2
