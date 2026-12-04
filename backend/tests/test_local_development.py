from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend import local_development
from backend.config import Settings
from backend.database import Base
from backend.main import create_app
from backend.seed import seed
from .fakes import docx_bytes


def test_local_auth_and_private_file_flow(tmp_path, monkeypatch):
    monkeypatch.setattr(local_development, "DATA", tmp_path / "files")
    settings = Settings(app_env="development", local_mode=True,
                        database_url=f"sqlite:///{(tmp_path / 'app.db').as_posix()}",
                        worker_enabled=False, supabase_url="", supabase_anon_key="",
                        supabase_service_role_key="", jina_api_key="")
    app = create_app(settings)
    Base.metadata.create_all(app.state.engine)
    seed(app.state.sessions)
    with TestClient(app) as client:
        assert client.get("/api/config").json()["localMode"] is True
        assert client.get("/api/me").status_code == 401
        payload = {"email": "candidate@example.invalid", "password": "password123",
                   "name": "Ứng viên", "role": "candidate"}
        assert client.post("/api/local-auth/register", json=payload).status_code == 200
        assert client.get("/api/me").json()["careerOnboardingPending"] is True
        file_content = docx_bytes()
        cv = client.post("/api/cvs", files={"file": ("test.docx", file_content)})
        assert cv.status_code == 201
        cv_id = cv.json()["id"]
        submitted = client.post("/api/jobs/frontend-react/applications", json={"cvId": cv_id, "agreed": True})
        assert submitted.status_code == 201
        assert client.get(f"/api/cvs/{cv_id}/download").content == file_content
        assert client.post("/api/local-auth/logout").status_code == 200
        assert client.get("/api/me").status_code == 401
        assert client.post("/api/local-auth/login", json={"email": payload["email"], "password": "wrongpass"}).status_code == 401
        assert client.post("/api/local-auth/login", json={"email": payload["email"], "password": payload["password"]}).status_code == 200
        assert client.get("/api/me/applications").json()["total"] == 1
        assert client.post("/api/local-auth/logout", headers={"origin": "https://example.com"}).status_code == 403
        assert client.get("/api/me", headers={"host": "example.com"}).status_code == 403


def test_production_cannot_enable_local_mode():
    with pytest.raises(RuntimeError):
        Settings(app_env="production", local_mode=True).validate()
