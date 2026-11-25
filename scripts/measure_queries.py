"""Run with python -m scripts.measure_queries. Isolated synthetic SQLite data only."""
import json
import tempfile
import time
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import event

from backend.auth import get_identity
from backend.config import ROOT, Settings
from backend.database import Base
from backend.main import create_app
from backend.models import Application, Company, CV, Job, User
from backend.tests.fakes import fake_identity


def main():
    with tempfile.TemporaryDirectory() as temporary:
        app = create_app(Settings(app_env="test", database_url="sqlite:///" + Path(temporary, "perf.db").as_posix(), worker_enabled=False))
        Base.metadata.create_all(app.state.engine)
        app.dependency_overrides[get_identity] = fake_identity
        with app.state.sessions() as db:
            db.add(User(id="recruiter-1", email="r@example.invalid", role="recruiter", name="Recruiter")); db.flush()
            db.add(Company(id="company", owner_id="recruiter-1", name="Synthetic")); db.flush()
            for index in range(20):
                db.add(Job(id=f"job{index}", company_id="company", title="Synthetic job", category="Test", location="Test", salary="Test", description=["Test"], requirements=["Test"]))
                db.add(CV(id=f"cv{index}", owner_id="recruiter-1", filename="synthetic.docx", content_hash="x" * 64, text="Synthetic CV text " * 30)); db.flush()
                db.add(Application(job_id="job0", cv_id=f"cv{index}", source="recruiter_upload", candidate_name="Synthetic"))
            db.commit()
        queries, results = [], {}
        def track(connection, cursor, statement, parameters, context, many):
            if statement.lstrip().upper().startswith("SELECT"):
                queries.append(statement)
        event.listen(app.state.engine, "before_cursor_execute", track)
        with TestClient(app) as client:
            for path in ("/api/jobs?pageSize=20", "/api/jobs/job0/applications?pageSize=20"):
                queries.clear(); started = time.perf_counter()
                response = client.get(path, headers={"Authorization": "Bearer recruiter"})
                results[path] = {"status": response.status_code, "selectQueries": len(queries), "ms": round((time.perf_counter() - started) * 1000, 2)}
                assert response.status_code == 200
        output = ROOT / "artifacts" / "performance-after.json"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps({"mode": "isolated-sqlite-synthetic-20-rows", "results": results,
            "note": "Query-count comparison; local timings are not a production latency benchmark."}, indent=2), encoding="utf-8")
        print(json.dumps(results))


if __name__ == "__main__":
    main()
