"""LOCCV application factory. No demo auth or AI fallback in production."""
import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from .ai import AnalysisWorker, make_analyzer
from .config import ROOT, Settings
from .database import make_database
from .files import SupabaseStorage
from .middleware import BodyLimitMiddleware
from .routes import applications, cvs, jobs, profiles


def create_app(settings=None):
    settings = settings or Settings()
    settings.validate()
    engine, sessions = make_database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app):
        worker_task = None
        if settings.worker_enabled:
            app.state.worker = AnalysisWorker(sessions, app.state.analyzer, settings)
            worker_task = asyncio.create_task(app.state.worker.run())
        yield
        if worker_task:
            worker_task.cancel()
            with suppress(asyncio.CancelledError):
                await worker_task
        engine.dispose()

    app = FastAPI(title="LOCCV API", version="2.0.0", lifespan=lifespan)
    app.add_middleware(BodyLimitMiddleware)
    app.state.settings, app.state.engine, app.state.sessions = settings, engine, sessions
    app.state.storage = SupabaseStorage(settings)
    app.state.analyzer = make_analyzer(settings)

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
        if request.url.path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/config")
    def public_config(request: Request):
        settings = request.app.state.settings
        return {"supabaseUrl": settings.supabase_url, "supabaseAnonKey": settings.supabase_anon_key,
                "configured": bool(settings.supabase_url and settings.supabase_anon_key),
                "aiService": "NineRouter" if settings.ai_provider == "nine_router" else "Gemini"}

    @app.get("/api/health")
    def health(request: Request):
        settings = request.app.state.settings
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1 FROM jobs LIMIT 1"))
        except Exception:
            return JSONResponse({"status": "unavailable", "database": False}, status_code=503)
        return {"status": "ok", "database": True, "authConfigured": bool(settings.supabase_anon_key),
                "aiConfigured": settings.ai_configured, "aiProvider": settings.ai_provider, "aiModel": settings.ai_model}

    for router in [profiles.router, jobs.router, cvs.router, applications.router]:
        app.include_router(router)

    dist = ROOT / "dist"
    if (dist / "assets").exists():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/")
    def index():
        if not (dist / "index.html").exists():
            return JSONResponse({"detail": "Chạy npm run build hoặc dùng Vite cho môi trường phát triển."}, status_code=503)
        return FileResponse(dist / "index.html")

    return app


app = create_app()
