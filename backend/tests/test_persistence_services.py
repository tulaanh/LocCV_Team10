import asyncio
from dataclasses import replace
from datetime import timedelta

import httpx
import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from backend.ai import AnalysisWorker
from backend.auth import get_identity
from backend.config import Settings
from backend.database import Base
from backend.evaluate import metrics
from backend.files import SupabaseStorage
from backend.main import create_app
from backend.models import Analysis, CV, now
from backend.schemas import AIResult
from .conftest import headers
from .fakes import fake_identity
from .test_workflows import apply, process


def test_lease_does_not_reset_live_work_and_recovers_expired(client, app, job, cv):
    apply(client, job, cv)
    with app.state.sessions() as db:
        task = db.scalar(select(Analysis))
        task.status, task.lease_owner = "running", "other-worker"
        task.lease_expires_at = now() + timedelta(minutes=10)
        db.commit()
    worker = AnalysisWorker(app.state.sessions, app.state.analyzer, app.state.settings)
    worker.recover()
    assert not asyncio.run(worker.run_once())
    with app.state.sessions() as db:
        task = db.scalar(select(Analysis))
        assert task.status == "running"
        task.lease_expires_at = now() - timedelta(seconds=1)
        db.commit()
    assert asyncio.run(worker.run_once())
    with app.state.sessions() as db:
        assert db.scalar(select(Analysis)).status == "completed"


def test_cancelled_request_returns_task_to_queue(client, app, job, cv):
    apply(client, job, cv)
    class Cancelled:
        async def analyze(self, *args):
            raise asyncio.CancelledError()
    worker = AnalysisWorker(app.state.sessions, Cancelled(), app.state.settings)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(worker.run_once())
    with app.state.sessions() as db:
        task = db.scalar(select(Analysis))
        assert task.status == "pending" and task.lease_owner is None


def test_worker_processes_pending_task_after_startup_database_failure(client, app, job, cv, monkeypatch):
    apply(client, job, cv)
    worker = AnalysisWorker(app.state.sessions, app.state.analyzer, app.state.settings)
    recover = worker.recover

    def fail_first_recovery():
        monkeypatch.setattr(worker, "recover", recover)
        raise OperationalError(None, None, OSError("database unavailable"))

    monkeypatch.setattr(worker, "recover", fail_first_recovery)

    async def run_until_processed():
        processed = asyncio.Event()
        run_once = worker.run_once

        async def observe_work():
            result = await run_once()
            if result:
                processed.set()
            return result

        monkeypatch.setattr(worker, "run_once", observe_work)
        task = asyncio.create_task(worker.run())
        try:
            await asyncio.wait_for(processed.wait(), timeout=8)
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(run_until_processed())
    with app.state.sessions() as db:
        assert db.scalar(select(Analysis)).status == "completed"


def test_completed_cache_shared_for_identical_content(client, app, job, cv):
    apply(client, job, cv)
    assert process(app)
    from .fakes import docx_bytes
    uploaded = client.post("/api/cvs", headers=headers("other"), files={"file": ("same.docx", docx_bytes())}).json()
    response = client.post(f"/api/jobs/{job['id']}/applications", headers=headers("other"), json={"cvId": uploaded['id'], "agreed": True, "aiConsent": True})
    assert response.status_code == 201, response.text
    assert response.json()["analysis"]["status"] == "completed"
    assert not process(app) and app.state.analyzer.analyze.await_count == 1


def test_recreate_app_keeps_database_and_external_object_store(client, app, job, cv):
    apply(client, job, cv)
    process(app)
    replacement = create_app(app.state.settings)
    replacement.dependency_overrides[get_identity] = fake_identity
    replacement.state.storage = app.state.storage  # Models external persistence across process restart.
    with TestClient(replacement) as restarted:
        assert restarted.get("/api/jobs").json()["total"] == 1
        assert restarted.get("/api/me/applications", headers=headers()).json()["total"] == 1
        assert restarted.get(f"/api/cvs/{cv['id']}/download", headers=headers()).status_code == 200
        assert restarted.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["counts"]["completed"] == 1


def test_private_storage_adapter_and_signed_url(monkeypatch):
    calls = []
    def request(method, url, headers, timeout, **kwargs):
        calls.append((method, url, kwargs))
        assert headers["Authorization"] == "Bearer server-key"
        if "/bucket/" in url:
            return httpx.Response(200, json={"public": False})
        if "/object/sign/" in url:
            assert kwargs["json"] == {"expiresIn": 60}
            return httpx.Response(200, json={"signedURL": "/object/sign/cvs/owner/cv.pdf?token=example"})
        return httpx.Response(200, json={})
    monkeypatch.setattr("backend.files.httpx.request", request)
    storage = SupabaseStorage(Settings(supabase_url="https://project.invalid", supabase_service_role_key="server-key"))
    storage.put("owner/cv.pdf", b"file", "application/pdf")
    assert storage.signed_url("owner/cv.pdf").startswith("https://project.invalid/storage/v1/object/sign/")
    storage.delete("owner/cv.pdf")
    assert len(calls) == 4


def test_public_bucket_rejected(monkeypatch):
    monkeypatch.setattr("backend.files.httpx.request", lambda *args, **kwargs: httpx.Response(200, json={"public": True}))
    storage = SupabaseStorage(Settings(supabase_url="https://project.invalid", supabase_service_role_key="server-key"))
    with pytest.raises(HTTPException) as error:
        storage.put("owner/cv.pdf", b"file", "application/pdf")
    assert error.value.status_code == 503


def test_evaluation_never_passes_partial_or_missing_scores():
    rows = [{"job": str(job), "expectedRank": rank, "score": 100 - rank * 20} for job in range(3) for rank in (1, 1, 2, 3, 4)]
    assert metrics(rows)["targetMet"]
    assert metrics(rows)["expectedPairs"] == 27
    assert not metrics(rows[:5])["targetMet"]
    rows[0]["score"] = None
    assert not metrics(rows)["targetMet"]
    assert metrics(rows)["coverage"] < 1


def test_migrations_upgrade_check_and_postgres_sql(tmp_path, monkeypatch):
    import backend.config
    class TestSettings:
        database_url = f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"
    monkeypatch.setattr(backend.config, "Settings", TestSettings)
    config = Config("alembic.ini")
    command.upgrade(config, "head")
    command.check(config)
    command.downgrade(config, "base")
    command.upgrade(config, "head")
    # PostgreSQL DDL generated without connecting to a live service.
    import io
    output = io.StringIO()
    config.output_buffer = output
    TestSettings.database_url = "postgresql+psycopg://unused@localhost/unused"
    command.upgrade(config, "head", sql=True)
    assert "ENABLE ROW LEVEL SECURITY" in output.getvalue()
    assert "lease_expires_at" in output.getvalue()
    assert "CREATE UNIQUE INDEX uq_users_normalized_email" in output.getvalue()
    assert "DROP CONSTRAINT uq_application_candidate_job" in output.getvalue()


def test_multiple_applications_migration_upgrade_and_downgrade_guard(tmp_path, monkeypatch):
    import backend.config
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import IntegrityError

    class TestSettings:
        database_url = f"sqlite:///{(tmp_path / 'multiple-apps.db').as_posix()}"

    monkeypatch.setattr(backend.config, "Settings", TestSettings)
    config = Config("alembic.ini")
    command.upgrade(config, "20261125_hr_screening")
    engine = create_engine(TestSettings.database_url)
    ts = "2026-11-25 00:00:00"
    insert_app = text(
        "INSERT INTO applications (id, job_id, candidate_id, cv_id, source, candidate_name, cover, ai_consent, status, created_at) "
        "VALUES (:id, 'job-1', 'cand-1', 'cv-1', 'website', 'Candidate', '', 1, 'received', :ts)"
    )
    try:
        with engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO users (id, email, role, name, phone) VALUES "
                "('rec-1', 'rec@example.invalid', 'recruiter', 'Recruiter', ''), "
                "('cand-1', 'cand@example.invalid', 'candidate', 'Candidate', '')"
            ))
            connection.execute(text(
                "INSERT INTO companies (id, owner_id, name, info, location) "
                "VALUES ('comp-1', 'rec-1', 'Company', '', 'HN')"
            ))
            connection.execute(text(
                "INSERT INTO jobs (id, company_id, title, category, location, salary, description, requirements, "
                "benefits, skills, experience, working_hours, weights, revision, is_open, created_at) VALUES "
                "('job-1', 'comp-1', 'Dev', 'IT', 'HN', '10M', '[]', '[]', '[]', '[]', '', 'Full', '{}', 1, 1, :ts)"
            ), {"ts": ts})
            connection.execute(text(
                "INSERT INTO cvs (id, owner_id, filename, storage_path, content_hash, text, created_at) "
                "VALUES ('cv-1', 'cand-1', 'cv.docx', NULL, 'hash1', 'Synthetic CV text for migration test.', :ts)"
            ), {"ts": ts})
            connection.execute(insert_app, {"id": "app-1", "ts": ts})
            connection.execute(text(
                "INSERT INTO analyses (id, application_id, job_id, revision, cache_key, model, prompt_version, "
                "snapshot, status, attempts, created_at, updated_at) VALUES "
                "('ana-1', 'app-1', 'job-1', 1, 'key-1', 'gemini-3.8-flash', 'hr-screening-v1', '{}', 'pending', 0, :ts, :ts)"
            ), {"ts": ts})
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(insert_app, {"id": "app-2", "ts": ts})

        command.upgrade(config, "head")
        with engine.begin() as connection:
            connection.execute(insert_app, {"id": "app-2", "ts": ts})
            assert connection.execute(text("SELECT count(*) FROM applications")).scalar() == 2
            assert connection.execute(text("SELECT count(*) FROM analyses")).scalar() == 1

        with pytest.raises(RuntimeError, match="nhiều hồ sơ"):
            command.downgrade(config, "20261125_hr_screening")

        with engine.begin() as connection:
            assert connection.execute(text("SELECT count(*) FROM applications")).scalar() == 2
            connection.execute(text("DELETE FROM applications WHERE id = 'app-2'"))

        command.downgrade(config, "20261125_hr_screening")
    finally:
        engine.dispose()


def test_email_migration_preserves_duplicate_accounts_for_manual_resolution(tmp_path, monkeypatch):
    import backend.config
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import IntegrityError

    class TestSettings:
        database_url = f"sqlite:///{(tmp_path / 'duplicate-email.db').as_posix()}"
    monkeypatch.setattr(backend.config, "Settings", TestSettings)
    config = Config("alembic.ini")
    command.upgrade(config, "20261109_analysis_debug_output")
    engine = create_engine(TestSettings.database_url)
    insert = text("INSERT INTO users (id, email, role, name, phone) VALUES (:id, :email, 'candidate', '', '')")
    try:
        with engine.begin() as connection:
            connection.execute(insert, [{"id": "a", "email": "Person@example.invalid"},
                                        {"id": "b", "email": " person@EXAMPLE.invalid "}])
        with pytest.raises(RuntimeError, match="Có email trùng"):
            command.upgrade(config, "head")
        with engine.begin() as connection:
            assert connection.execute(text("SELECT count(*) FROM users")).scalar() == 2
            connection.execute(text("UPDATE users SET email = 'different@example.invalid' WHERE id = 'b'"))
        command.upgrade(config, "head")
        with pytest.raises(IntegrityError), engine.begin() as connection:
            connection.execute(insert, {"id": "c", "email": " person@example.invalid "})
    finally:
        engine.dispose()


def test_streamed_upload_limit(client):
    def chunks():
        for _ in range(53):
            yield b"x" * (1024 * 1024)
    response = client.post("/api/cvs", content=chunks(), headers={**headers(), "Content-Type": "multipart/form-data; boundary=fake"})
    assert response.status_code == 413


def test_timestamp_is_unambiguous(client, job):
    assert client.get(f"/api/jobs/{job['id']}").json()["createdAt"].endswith("+00:00")
