from dataclasses import replace

from backend.ai import GeminiAnalyzer, make_analyzer
from backend.config import Settings
from .conftest import headers
from .test_workflows import apply


def test_gemini_is_the_only_analysis_provider():
    settings = Settings(gemini_api_key="test-key", gemini_model="gemini-test")
    assert isinstance(make_analyzer(settings), GeminiAnalyzer)
    assert settings.ai_provider == "gemini"
    assert settings.ai_model == settings.analysis_model == "gemini-test"
    assert settings.ai_configured


def test_public_config_and_health_report_direct_gemini(client, app):
    app.state.settings = replace(app.state.settings, gemini_api_key="test-key", gemini_model="gemini-test")
    config = client.get("/api/config").json()
    health = client.get("/api/health").json()
    assert config["aiService"] == "Gemini"
    assert health["aiProvider"] == "gemini"
    assert health["aiModel"] == "gemini-test"
    assert "test-key" not in str(config)


def test_model_change_keeps_old_analysis_visible_and_creates_gemini_task(client, app, job, cv):
    apply(client, job, cv)
    original_model = app.state.settings.analysis_model
    app.state.settings = replace(app.state.settings, gemini_model="gemini-next")
    endpoint = f"/api/jobs/{job['id']}/analyses"
    previous = client.get(endpoint, headers=headers("recruiter")).json()
    assert previous["total"] == 1
    assert previous["items"][0]["provider"] == "gemini"
    assert previous["items"][0]["configStale"] is True
    response = client.post(endpoint, headers=headers("recruiter"), json={})
    assert response.status_code == 202
    assert client.get(endpoint, headers=headers("recruiter")).json()["total"] == 2
    with app.state.sessions() as db:
        from sqlalchemy import select
        from backend.models import Analysis

        assert {row.model for row in db.scalars(select(Analysis)).all()} == {original_model, "gemini-next"}
