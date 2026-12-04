import asyncio
from dataclasses import replace

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select

from backend.ai import AnalysisWorker, GeminiAnalyzer, gemini_response_schema, safe_error, validate_evidence
from backend.auth import Identity, get_identity
from backend.config import Settings
from backend.main import create_app
from backend.models import Analysis, User
from backend.routes.applications import csv_safe
from backend.rubric import evaluate_screening
from backend.schemas import AIResult, EvidenceRepair, RequirementMatch
from .conftest import headers
from .test_workflows import apply, process


def test_missing_and_expired_auth_is_never_demo(client, app, monkeypatch):
    app.dependency_overrides.clear()
    assert client.get("/api/me", headers=headers("candidate")).status_code == 503
    app.state.settings = replace(app.state.settings, supabase_url="https://auth.invalid", supabase_anon_key="public")
    monkeypatch.setattr(app.state.service_http, "get", lambda *args, **kwargs: httpx.Response(401))
    assert client.get("/api/me", headers=headers("expired")).status_code == 401


def test_verified_auth_stores_role_once(client, app, monkeypatch):
    app.dependency_overrides.clear()
    app.state.settings = replace(app.state.settings, supabase_url="https://auth.invalid", supabase_anon_key="public")
    metadata = {"role": "candidate", "name": "Verified User"}
    def verify(url, headers, timeout):
        assert headers["Authorization"] == "Bearer verified"
        return httpx.Response(200, json={"id": "verified-user", "email": "verified@example.invalid", "user_metadata": metadata})
    monkeypatch.setattr(app.state.service_http, "get", verify)
    assert client.get("/api/me", headers=headers("verified")).json()["role"] == "candidate"
    metadata["role"] = "recruiter"
    assert client.get("/api/me", headers=headers("verified")).json()["role"] == "candidate"


def test_email_normalization_and_conflicting_identity_return_409(client, app):
    app.dependency_overrides[get_identity] = lambda: Identity("first", " Person@Example.invalid ", "candidate")
    first = client.get("/api/me")
    assert first.status_code == 200
    assert first.json()["email"] == "person@example.invalid"
    app.dependency_overrides[get_identity] = lambda: Identity("second", "PERSON@example.invalid", "recruiter")
    response = client.get("/api/me")
    assert response.status_code == 409
    # A failed insert must not change the original account or create another.
    with app.state.sessions() as db:
        assert db.get(User, "second") is None
        assert db.get(User, "first").role == "candidate"


def test_database_rejects_case_and_space_variants(app):
    from sqlalchemy.exc import IntegrityError
    with app.state.sessions() as db:
        db.add(User(id="first", email="Person@example.invalid", role="candidate"))
        db.commit()
        db.add(User(id="second", email=" person@EXAMPLE.invalid ", role="candidate"))
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()


def test_model_timeout_fails_without_zero_score(client, app, job, cv):
    apply(client, job, cv)
    class Slow:
        async def analyze(self, *args):
            await asyncio.sleep(5)
    worker = AnalysisWorker(app.state.sessions, Slow(), replace(app.state.settings, ai_timeout=0.001))
    # Avoid retry sleeps in this test while retaining actual timeout behavior.
    original_sleep = asyncio.sleep
    async def fast_sleep(seconds):
        if seconds == 5:
            await original_sleep(5)
    from unittest.mock import patch
    with patch("backend.ai.asyncio.sleep", fast_sleep):
        asyncio.run(worker.run_once())
    with app.state.sessions() as db:
        row = db.scalar(select(Analysis))
        assert row.status == "failed" and row.recommendation is None and row.attempts == 3
        assert "thời gian" in row.error


def test_quota_error_is_safe_and_retryable(client, app, job, cv):
    apply(client, job, cv)
    class QuotaError(Exception):
        code = 429
    class Quota:
        async def analyze(self, *args):
            raise QuotaError("SECRET CV CONTENT API KEY")
    worker = AnalysisWorker(app.state.sessions, Quota(), app.state.settings)
    from unittest.mock import patch
    async def no_sleep(_):
        pass
    with patch("backend.ai.asyncio.sleep", no_sleep):
        asyncio.run(worker.run_once())
    response = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()
    assert response["items"][0]["status"] == "failed"
    assert response["items"][0]["recommendation"] is None
    assert "SECRET" not in str(response)
    client.post(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter"), json={})
    assert process(app)
    assert client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["counts"]["completed"] == 1


def test_invalid_ai_and_daily_limit(client, app, job, cv):
    apply(client, job, cv)
    class Invalid:
        async def analyze(self, *args):
            return {"skills": {"score": 999}}
    worker = AnalysisWorker(app.state.sessions, Invalid(), replace(app.state.settings, ai_daily_limit=1))
    asyncio.run(worker.run_once())
    with app.state.sessions() as db:
        task = db.scalar(select(Analysis))
        assert task.status == "failed" and task.recommendation is None and "không hợp lệ" in task.error
    client.post(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter"), json={})
    asyncio.run(worker.run_once())
    with app.state.sessions() as db:
        assert "giới hạn AI trong ngày" in db.scalar(select(Analysis)).error


def test_unsupported_evidence_and_screening_rules():
    criteria = [
        {"id": "req-1", "text": "React", "category": "skills", "importance": "required", "full": "f", "partial": "p"},
        {"id": "req-2", "text": "Testing", "category": "skills", "importance": "preferred", "full": "f", "partial": "p"},
    ]
    result = AIResult(
        extractedSkills=["React"],
        requirementMatches=[
            RequirementMatch(requirementId="req-1", evidence=["React"], missing=[], explanation="Known skill", status="met"),
            RequirementMatch(requirementId="req-2", evidence=[], missing=["Chưa rõ kiểm thử"], explanation="Missing", status="not_evidenced"),
        ],
        strengths=["Có kinh nghiệm React"],
        concerns=["Chưa rõ kinh nghiệm Testing"],
        interviewQuestions=[],
        summary="Phù hợp",
    )
    assert evaluate_screening(result.requirementMatches, criteria)["recommendation"] == "interview"
    validate_evidence(result, "Experienced with React and testing", {"criteria": criteria})
    with pytest.raises(ValueError):
        validate_evidence(result, "Experienced with Excel only", {"criteria": criteria})
    assert csv_safe("=HYPERLINK(\"bad\")").startswith("'")
    assert csv_safe(0) == "0"


def test_gemini_sdk_boundary_and_no_tools(monkeypatch):
    from google import genai
    captured = {}
    result = AIResult(
        extractedSkills=[],
        requirementMatches=[RequirementMatch(requirementId="REQ-1", evidence=[], missing=["No evidence"], explanation="Missing", status="not_evidenced")],
        strengths=[],
        concerns=["No evidence"],
        interviewQuestions=[],
        summary="Missing",
    )
    class Response:
        text = result.model_dump_json()
    class Models:
        async def generate_content(self, **kwargs):
            captured.update(kwargs)
            return Response()
    class Aio:
        models = Models()
        async def aclose(self):
            pass
    class Client:
        aio = Aio()
        def __init__(self, **kwargs):
            captured["client"] = kwargs
        def close(self):
            pass
    monkeypatch.setattr(genai, "Client", Client)
    adapter = GeminiAnalyzer(Settings(gemini_api_key="not-a-real-key", ai_timeout=60))
    assert asyncio.run(adapter.analyze("CV text", {"title": "React"}, "test-model")) == result
    assert captured["client"]["http_options"].timeout == 60000
    assert captured["config"].response_schema == gemini_response_schema(AIResult)
    assert captured["config"].temperature == 0.0
    assert captured["config"].seed == 0
    assert not captured["config"].tools


def test_gemini_repair_schema_requires_details_and_omits_status():
    schema = gemini_response_schema(EvidenceRepair)
    verification = schema["$defs"]["VerificationRepair"]
    assert verification["properties"]["missing"]["minItems"] == 1
    assert set(verification["properties"]) == {"requirementId", "missing"}
    assert set(schema["$defs"]["CitationRepair"]["properties"]) == {"requirementId", "evidence"}


def test_production_refuses_local_database():
    with pytest.raises(RuntimeError, match="PostgreSQL"):
        create_app(Settings(app_env="production", database_url="sqlite:///:memory:"))
