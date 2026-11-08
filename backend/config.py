"""Runtime configuration. Secrets never leave the backend."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./loccv.db")
    supabase_url: str = os.getenv("SUPABASE_URL", "").rstrip("/")
    supabase_anon_key: str = os.getenv("SUPABASE_ANON_KEY", "")
    supabase_service_role_key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
    cv_bucket: str = os.getenv("SUPABASE_CV_BUCKET", "cvs")
    gemini_api_key: str = os.getenv("GEMINI_API_KEY", "")
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
    ai_timeout: float = float(os.getenv("AI_TIMEOUT_SECONDS", "60"))
    ai_interval: float = float(os.getenv("AI_REQUEST_INTERVAL_SECONDS", "12"))
    ai_daily_limit: int = int(os.getenv("AI_MAX_REQUESTS_PER_DAY", "20"))
    worker_enabled: bool = os.getenv("WORKER_ENABLED", "true").lower() == "true"

    def validate(self):
        if self.app_env == "production":
            if not self.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
                raise RuntimeError("Production requires PostgreSQL; local SQLite is development-only.")
            if not all((self.supabase_url, self.supabase_anon_key, self.supabase_service_role_key, self.gemini_api_key)):
                raise RuntimeError("Missing Supabase/Gemini production configuration.")
        if self.ai_daily_limit < 1 or self.ai_interval < 0 or self.ai_timeout <= 0:
            raise RuntimeError("Invalid AI limits.")
