"""LOCCV application factory. No demo auth or AI fallback in production."""
import asyncio
import re
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from sqlalchemy import text

from .ai import AnalysisWorker, GeminiAnalyzer, make_analyzer, reserve_ai_request
from .config import ROOT, Settings
from .criterion_embeddings import CriterionEmbedder
from .database import make_database
from .files import SupabaseStorage
from .local_development import LocalStorage, router as local_auth_router
from .middleware import BodyLimitMiddleware
from .recommendation_worker import refresh_loop
from .routes import applications, cvs, jobs, profiles, quality, recommendations


VERSIONED_ASSET = re.compile(r"/assets/[^/]+-[A-Za-z0-9_-]{8}\.(?:css|js)")


def create_app(settings=None):
    settings = settings or Settings()
    settings.validate()
    engine, sessions = make_database(settings.database_url)
    service_http = httpx.Client(timeout=20, follow_redirects=False,
        limits=httpx.Limits(max_connections=20, max_keepalive_connections=10, keepalive_expiry=30))

    @asynccontextmanager
    async def lifespan(app):
        tasks = []
        if settings.worker_enabled:
            app.state.worker = AnalysisWorker(sessions, app.state.analyzer, settings)
            tasks.append(asyncio.create_task(app.state.worker.run()))
            if settings.recommendations_available and settings.jina_api_key:
                tasks.append(asyncio.create_task(refresh_loop(sessions, app.state.criteria_embedder)))
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            for task in tasks:
                with suppress(asyncio.CancelledError):
                    await task
            service_http.close()
            engine.dispose()

    app = FastAPI(title="LOCCV API", version="2.0.0", lifespan=lifespan)
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(GZipMiddleware, minimum_size=1000, compresslevel=4)
    app.state.settings, app.state.engine, app.state.sessions = settings, engine, sessions
    app.state.service_http = service_http
    app.state.storage = LocalStorage() if settings.local_mode else SupabaseStorage(settings, client=service_http)
    app.state.analyzer = make_analyzer(settings, lambda: reserve_ai_request(sessions, settings))
    app.state.job_drafter = GeminiAnalyzer(settings)
    app.state.criteria_embedder = CriterionEmbedder(settings.jina_api_key, service_http)

    @app.middleware("http")
    async def request_limits(request: Request, call_next):
        length = request.headers.get("content-length")
        if length:
            try:
                if int(length) > 52 * 1024 * 1024:
                    return JSONResponse({"detail": "Yêu cầu vượt giới hạn 52 MB."}, status_code=413)
            except ValueError:
                return JSONResponse({"detail": "Content-Length không hợp lệ."}, status_code=400)
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        path = request.url.path
        if path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        elif response.status_code in (200, 304) and VERSIONED_ASSET.fullmatch(path):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response

    @app.get("/api/config")
    def public_config(request: Request):
        settings = request.app.state.settings
        return {"supabaseUrl": "" if settings.local_mode else settings.supabase_url,
                "supabaseAnonKey": "" if settings.local_mode else settings.supabase_anon_key,
                "configured": settings.local_mode or bool(settings.supabase_url and settings.supabase_anon_key),
                "aiEnabled": settings.ai_configured and settings.worker_enabled,
                "aiService": "Gemini", "recommendationsEnabled": settings.recommendations_available,
                "localMode": settings.local_mode}

    @app.get("/api/health")
    def health(request: Request):
        settings = request.app.state.settings
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1 FROM jobs LIMIT 1"))
        except Exception:
            return JSONResponse({"status": "unavailable", "database": False}, status_code=503)
        return {"status": "ok", "database": True, "authConfigured": bool(settings.supabase_anon_key),
                "aiConfigured": settings.ai_configured, "aiProvider": "gemini", "aiModel": settings.ai_model}

    for router in [profiles.router, jobs.router, cvs.router, applications.router, quality.router, recommendations.router, local_auth_router]:
        app.include_router(router)

    dist = ROOT / "dist"
    if (dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    def index():
        if not (dist / "index.html").exists():
            return JSONResponse({"detail": "Chạy npm run build hoặc dùng Vite cho môi trường phát triển."}, status_code=503)
        return FileResponse(dist / "index.html", headers={"Cache-Control": "no-cache"})

    return app


app = create_app()
