from dataclasses import replace

from backend.ai import GeminiAnalyzer, make_analyzer, safe_error
from backend.config import Settings


def test_make_analyzer_always_uses_gemini():
    settings = Settings(gemini_api_key="test-gemini-secret", gemini_model="gemini-3.5-flash-lite", ai_interval=0)
    assert isinstance(make_analyzer(settings), GeminiAnalyzer)
    assert settings.ai_configured is True
    assert settings.ai_model == "gemini-3.5-flash-lite"
    assert settings.analysis_model == "gemini-3.5-flash-lite"


def test_public_config_and_health_expose_gemini_without_leaking_key(client, app):
    original = app.state.settings
    app.state.settings = replace(original, gemini_api_key="test-gemini-secret")
    try:
        config_res = client.get("/api/config")
        assert config_res.status_code == 200
        body = config_res.json()
        assert body["aiService"] == "Gemini"
        assert "test-gemini-secret" not in config_res.text

        health_res = client.get("/api/health")
        assert health_res.status_code == 200
        health = health_res.json()
        assert health["aiProvider"] == "gemini"
        assert health["aiConfigured"] is True
        assert "test-gemini-secret" not in health_res.text
    finally:
        app.state.settings = original


def test_safe_error_never_leaks_gemini_key():
    err = RuntimeError("https://generativelanguage.googleapis.com/v1?key=AIzaFakeSecret123")
    cleaned = safe_error(err)
    assert "AIzaFakeSecret123" not in cleaned
