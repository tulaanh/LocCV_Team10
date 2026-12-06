import os
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from backend.auth import get_identity
from backend.config import Settings
from backend.database import Base
from backend.main import create_app
from .fakes import MemoryStorage, docx_bytes, fake_analysis, fake_identity


@pytest.fixture
def app(tmp_path):
    database_url = os.getenv("TEST_DATABASE_URL", f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    if not database_url.startswith("sqlite"):
        target = make_url(database_url)
        if target.host not in ("127.0.0.1", "localhost") or target.database != "loccv_test":
            raise RuntimeError("Destructive fixture cleanup is restricted to localhost/loccv_test.")
    settings = Settings(database_url=database_url, worker_enabled=False, app_env="test", ai_interval=0, ai_timeout=0.1,
                        supabase_url="", supabase_anon_key="", supabase_service_role_key="",
                        gemini_api_key="", jina_api_key="")
    application = create_app(settings)
    if not database_url.startswith("sqlite"):
        Base.metadata.drop_all(application.state.engine)
    Base.metadata.create_all(application.state.engine)
    application.dependency_overrides[get_identity] = fake_identity
    application.state.storage = MemoryStorage()
    application.state.analyzer = SimpleNamespace(analyze=AsyncMock(side_effect=fake_analysis))
    return application


@pytest.fixture
def client(app):
    with TestClient(app) as client:
        yield client


def headers(role="candidate"):
    return {"Authorization": f"Bearer {role}"}


@pytest.fixture
def job_body():
    return {"title": "Frontend React", "category": "Công nghệ thông tin", "location": "Hà Nội", "salary": "15 - 25 triệu",
            "description": ["Build a React application"], "requirements": ["React, TypeScript, testing"],
            "skills": ["React", "TypeScript"], "experience": "2 years", "benefits": [], "workingHours": "Toàn thời gian",
            "weights": {"skills": 50, "experience": 30, "projects": 20}, "isOpen": True}


@pytest.fixture
def job(client, job_body):
    response = client.put("/api/me/company", json={"name": "Test Company", "info": "Synthetic company", "location": "Hà Nội"}, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    response = client.post("/api/jobs", json=job_body, headers=headers("recruiter"))
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture
def cv(client):
    response = client.post("/api/cvs", files={"file": ("candidate.docx", docx_bytes())}, headers=headers())
    assert response.status_code == 201, response.text
    return response.json()
