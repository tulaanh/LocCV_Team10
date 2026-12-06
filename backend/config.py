"""Runtime configuration. Secrets never leave the backend."""
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = field(default=os.getenv("DATABASE_URL", "sqlite:///./loccv.db"), repr=False)
    supabase_url: str = os.getenv("SUPABASE_URL", "").rstrip("/")
    supabase_anon_key: str = os.getenv("SUPABASE_ANON_KEY", "")
    supabase_service_role_key: str = field(default=os.getenv("SUPABASE_SERVICE_ROLE_KEY", ""), repr=False)
    cv_bucket: str = os.getenv("SUPABASE_CV_BUCKET", "cvs")
    gemini_api_key: str = field(default=os.getenv("GEMINI_API_KEY", ""), repr=False)
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
    embedding_api_key: str = field(default=os.getenv("EMBEDDING_API_KEY", os.getenv("GEMINI_API_KEY", "")), repr=False)
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "gemini-embedding-001")
    embedding_dimensions: int = int(os.getenv("EMBEDDING_DIMENSIONS", "768"))
    embedding_enabled: bool = os.getenv("EMBEDDING_ENABLED", "true").lower() == "true"
    ai_timeout: float = float(os.getenv("AI_TIMEOUT_SECONDS", "60"))
    ai_interval: float = float(os.getenv("AI_REQUEST_INTERVAL_SECONDS", "12"))
    ai_daily_limit: int = int(os.getenv("AI_MAX_REQUESTS_PER_DAY", "20"))
    worker_enabled: bool = os.getenv("WORKER_ENABLED", "true").lower() == "true"

    @property
    def ai_model(self):
        return self.gemini_model

    @property
    def ai_configured(self):
        return bool(self.gemini_api_key and self.gemini_model)

    @property
    def analysis_model(self):
        return self.gemini_model

    def validate(self):
        if not self.ai_model or len(self.analysis_model) > 120:
            raise RuntimeError("AI model ID is empty or too long.")
        if self.app_env == "production":
            if not self.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
                raise RuntimeError("Production requires PostgreSQL; local SQLite is development-only.")
            if not all((self.supabase_url, self.supabase_anon_key, self.supabase_service_role_key, self.ai_configured)):
                raise RuntimeError("Missing Supabase/AI production configuration.")
        if self.ai_daily_limit < 1 or self.ai_interval < 0 or self.ai_timeout <= 0:
            raise RuntimeError("Invalid AI limits.")
        if self.embedding_dimensions != 768:
            raise RuntimeError("EMBEDDING_DIMENSIONS must be 768 for the pgvector migration.")

    @property
    def ai_provider(self):
        return "gemini"
