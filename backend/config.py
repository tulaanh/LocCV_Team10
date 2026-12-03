"""Runtime configuration. Secrets never leave the backend."""
import hashlib
import math
import os
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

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
    gemini_model: str = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    gemini_job_draft_model: str = os.getenv("GEMINI_JOB_DRAFT_MODEL", "").strip()
    ai_provider: str = os.getenv("AI_PROVIDER", "gemini").strip().lower()
    nine_router_base_url: str = os.getenv("NINE_ROUTER_BASE_URL", "").strip().rstrip("/")
    nine_router_api_key: str = field(default=os.getenv("NINE_ROUTER_API_KEY", ""), repr=False)
    nine_router_model: str = os.getenv("NINE_ROUTER_MODEL", "HR-TECH").strip()
    ai_timeout: float = float(os.getenv("AI_TIMEOUT_SECONDS", "60"))
    ai_interval: float = float(os.getenv("AI_REQUEST_INTERVAL_SECONDS", "12"))
    ai_daily_limit: int = int(os.getenv("AI_MAX_REQUESTS_PER_DAY", "20"))
    ai_temperature: float = float(os.getenv("AI_TEMPERATURE", "0"))
    ai_consensus_runs: int = int(os.getenv("AI_CONSENSUS_RUNS", "1"))
    worker_enabled: bool = os.getenv("WORKER_ENABLED", "true").lower() == "true"
    jina_api_key: str = field(default=os.getenv("JINA_API_KEY", "").strip(), repr=False)
    criteria_min_similarity: float = float(os.getenv("CRITERIA_MIN_SIMILARITY", "0.40"))
    criteria_topic_min_similarity: float = float(os.getenv("CRITERIA_TOPIC_MIN_SIMILARITY", "0.55"))

    @property
    def ai_model(self):
        return self.nine_router_model if self.ai_provider == "nine_router" else self.gemini_model

    @property
    def ai_configured(self):
        if self.ai_provider == "nine_router":
            return bool(self.nine_router_base_url and self.nine_router_api_key and self.nine_router_model)
        return bool(self.gemini_api_key and self.gemini_model)

    @property
    def analysis_model(self):
        # Keep provider/endpoint provenance in the existing task identity. Never include keys.
        if self.ai_provider == "nine_router":
            endpoint = hashlib.sha256(self.nine_router_base_url.encode()).hexdigest()[:8]
            return f"nine_router:{endpoint}:{self.nine_router_model}"
        return self.gemini_model

    def validate(self):
        if not 0 <= self.criteria_min_similarity < 1:
            raise RuntimeError("CRITERIA_MIN_SIMILARITY must be between 0 (inclusive) and 1 (exclusive).")
        if not 0 <= self.criteria_topic_min_similarity <= 1:
            raise RuntimeError("CRITERIA_TOPIC_MIN_SIMILARITY must be between 0 and 1.")
        if self.ai_provider not in ("gemini", "nine_router"):
            raise RuntimeError("AI_PROVIDER must be gemini or nine_router.")
        if self.ai_provider == "nine_router":
            try:
                parsed = urlsplit(self.nine_router_base_url)
                if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
                        or parsed.query or parsed.fragment or not parsed.path.endswith("/v1")):
                    raise ValueError()
            except ValueError:
                raise RuntimeError("NINE_ROUTER_BASE_URL must be an HTTPS /v1 URL without credentials or query parameters.") from None
        if not self.ai_model or len(self.analysis_model) > 120:
            raise RuntimeError("AI model ID is empty or too long.")
        if self.app_env == "production":
            if not self.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
                raise RuntimeError("Production requires PostgreSQL; local SQLite is development-only.")
            if not all((self.supabase_url, self.supabase_anon_key, self.supabase_service_role_key, self.ai_configured)):
                raise RuntimeError("Missing Supabase/AI production configuration.")
        if (not math.isfinite(self.ai_interval) or not math.isfinite(self.ai_timeout)
                or not math.isfinite(self.ai_temperature) or not (0 <= self.ai_temperature <= 2)
                or isinstance(self.ai_consensus_runs, bool) or not isinstance(self.ai_consensus_runs, int)
                or not (1 <= self.ai_consensus_runs <= 5)
                or self.ai_daily_limit < 1 or self.ai_interval < 0 or self.ai_timeout <= 0):
            raise RuntimeError("Invalid AI limits.")
