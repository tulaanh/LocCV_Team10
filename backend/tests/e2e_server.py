"""Isolated browser-test server with test auth/storage and optional fixture AI.

Do not deploy this module. Run backend.main:app in development/production.
"""
import os
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import uvicorn

from backend.ai import AnalysisFailure
from backend.auth import get_identity
from backend.config import ROOT, Settings
from backend.database import Base
from backend.main import create_app
from backend.seed import seed
from .fakes import MemoryStorage, docx_bytes, fake_analysis, fake_identity, scanned_pdf_bytes

temporary = tempfile.TemporaryDirectory(prefix="loccv-e2e-")
fake_ai = os.getenv("LOCCV_E2E_FAKE_AI") == "1"
ai_settings = dict(gemini_api_key="e2e-fixture", gemini_model="fixture-analysis",
                   worker_enabled=True, ai_consensus_runs=1, jina_api_key="") if fake_ai else {}
app = create_app(Settings(app_env="test", database_url=f"sqlite:///{(Path(temporary.name) / 'e2e.db').as_posix()}",
                          supabase_url="https://supabase.test", supabase_anon_key="test-public-key",
                          ai_interval=0.05, **ai_settings))
Base.metadata.create_all(app.state.engine)
seed(app.state.sessions, owner_id="recruiter-1")
app.dependency_overrides[get_identity] = fake_identity
app.state.storage = MemoryStorage()
if fake_ai:
    app.state.analyzer = SimpleNamespace(analyze=fake_analysis)
    app.state.job_drafter = SimpleNamespace(
        draft_job=AsyncMock(side_effect=AnalysisFailure("Playwright supplies the job draft response."))
    )
fixtures = ROOT / "artifacts" / "fixtures"
fixtures.mkdir(parents=True, exist_ok=True)
(fixtures / "candidate.docx").write_bytes(docx_bytes())
(fixtures / "imported.docx").write_bytes(docx_bytes("Synthetic imported candidate: React TypeScript developer. Five years of web development and component testing experience."))
(fixtures / "career-profile.docx").write_bytes(docx_bytes("CV thử nghiệm với kỹ năng ReactJS, TypeScript và Python trong dự án giao diện."))
(fixtures / "broken.pdf").write_bytes(b"not-a-pdf")
(fixtures / "scanned.pdf").write_bytes(scanned_pdf_bytes())

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, access_log=False)
