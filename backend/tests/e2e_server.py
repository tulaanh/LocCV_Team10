"""Isolated browser-test server. External services are replaced ONLY here.

Do not deploy this module. Run backend.main:app in development/production.
"""
import tempfile
from pathlib import Path

import uvicorn

from backend.auth import get_identity
from backend.config import ROOT, Settings
from backend.database import Base
from backend.main import create_app
from backend.seed import seed
from .fakes import FakeAnalyzer, MemoryStorage, docx_bytes, fake_identity, scanned_pdf_bytes

temporary = tempfile.TemporaryDirectory(prefix="loccv-e2e-")
app = create_app(Settings(app_env="test", database_url=f"sqlite:///{(Path(temporary.name) / 'e2e.db').as_posix()}",
                          supabase_url="https://supabase.test", supabase_anon_key="test-public-key",
                          gemini_api_key="test-only-not-used", ai_provider="gemini", ai_interval=0.05))
Base.metadata.create_all(app.state.engine)
seed(app.state.sessions, owner_id="recruiter-1")
app.dependency_overrides[get_identity] = fake_identity
app.state.storage = MemoryStorage()
app.state.analyzer = FakeAnalyzer()
fixtures = ROOT / "artifacts" / "fixtures"
fixtures.mkdir(parents=True, exist_ok=True)
(fixtures / "candidate.docx").write_bytes(docx_bytes())
(fixtures / "imported.docx").write_bytes(docx_bytes("Synthetic imported candidate: React TypeScript developer. Five years of web development and component testing experience."))
(fixtures / "broken.pdf").write_bytes(b"not-a-pdf")
(fixtures / "scanned.pdf").write_bytes(scanned_pdf_bytes())

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765, access_log=False)
