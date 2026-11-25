"""Explicit service preflight; --setup-storage creates a private CV bucket."""
import argparse
import asyncio
import json

import httpx
from sqlalchemy import text

from .ai import make_analyzer, reserve_ai_request, safe_error, validate_evidence
from .config import Settings
from .database import make_database


def check_ai_access(settings):
    """Check the router gate without sending a CV or consuming generation quota."""
    if settings.ai_provider != "nine_router":
        raise SystemExit("Use --test-ai to verify the configured Gemini model with fictional data.")
    if not settings.ai_configured:
        raise SystemExit("NineRouter endpoint, key or model is missing in .env.")
    try:
        response = httpx.get(settings.nine_router_base_url + "/models",
                             headers={"Authorization": "Bearer " + settings.nine_router_api_key},
                             timeout=25, follow_redirects=False)
        response.raise_for_status()
        data = response.json()
        models = [row.get("id") for row in data.get("data", []) if isinstance(row, dict)]
    except Exception as error:
        raise SystemExit("AI access check failed: " + safe_error(error).encode("ascii", "backslashreplace").decode()) from None
    return {"provider": settings.ai_provider, "endpoint": settings.nine_router_base_url,
            "model": settings.ai_model, "authenticated": True, "modelListed": settings.ai_model in models}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--setup-storage", action="store_true")
    parser.add_argument("--test-ai", action="store_true", help="Makes one AI request with fictional data through the configured provider")
    parser.add_argument("--check-ai-access", action="store_true", help="Check NineRouter authentication and model listing without sending a CV")
    args = parser.parse_args()
    settings = Settings()
    settings.validate()
    if args.check_ai_access:
        result = check_ai_access(settings)
        print(json.dumps(result))
        if not result["modelListed"]:
            raise SystemExit("Authenticated, but the configured model/alias is not listed. Check NINE_ROUTER_MODEL.")
        return
    missing = [name for name, value in {"SUPABASE_URL": settings.supabase_url, "SUPABASE_ANON_KEY": settings.supabase_anon_key, "SUPABASE_SERVICE_ROLE_KEY": settings.supabase_service_role_key}.items() if not value]
    if missing:
        raise SystemExit("Missing configuration: " + ", ".join(missing))
    engine, sessions = make_database(settings.database_url)
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1 FROM jobs LIMIT 1"))
        print("Database schema: OK")
        with httpx.Client(base_url=settings.supabase_url, headers={"apikey": settings.supabase_service_role_key, "Authorization": f"Bearer {settings.supabase_service_role_key}"}, timeout=20) as client:
            response = client.get(f"/storage/v1/bucket/{settings.cv_bucket}")
            if response.status_code in (400, 404) and args.setup_storage:
                response = client.post("/storage/v1/bucket", json={"id": settings.cv_bucket, "name": settings.cv_bucket, "public": False, "file_size_limit": 5 * 1024 * 1024,
                    "allowed_mime_types": ["application/pdf", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain"]})
                if not response.is_success:
                    raise SystemExit("Could not create private CV bucket. Check Storage permissions.")
                response = client.get(f"/storage/v1/bucket/{settings.cv_bucket}")
            if not response.is_success or response.json().get("public") is not False:
                raise SystemExit("CV bucket missing or public. Create a PRIVATE bucket before continuing.")
            bucket = response.json()
            allowed = bucket.get("allowed_mime_types")
            if allowed is not None and "text/plain" not in allowed:
                if not args.setup_storage:
                    raise SystemExit("CV bucket does not allow text/plain. Run --setup-storage to enable text CVs.")
                update = client.put(f"/storage/v1/bucket/{settings.cv_bucket}", json={"public": False, "file_size_limit": bucket.get("file_size_limit"), "allowed_mime_types": [*allowed, "text/plain"]})
                if not update.is_success:
                    raise SystemExit("Could not enable text/plain in the private CV bucket.")
            print("Private CV bucket: OK")
        if args.test_ai:
            if not settings.ai_configured:
                raise SystemExit("AI provider configuration is missing.")
            cv_text = "Fictional applicant: React developer with two years of web experience."
            criteria = [{"id": "REQ-1", "text": "React", "category": "skills", "importance": "required",
                         "full": "Có kinh nghiệm làm việc với React.", "partial": "Có đề cập React."}]
            snapshot = {"title": "React developer", "requirements": ["React"], "criteria": criteria, "criteriaSource": "auto_from_jd"}
            try:
                reserve_ai_request(sessions, settings)
                result = asyncio.run(make_analyzer(settings, lambda: reserve_ai_request(sessions, settings)).analyze(cv_text, snapshot, settings.analysis_model))
                validate_evidence(result, cv_text, snapshot)
            except Exception as error:
                raise SystemExit("AI preflight failed: " + safe_error(error)) from None
            print(f"AI structured response and evidence: OK (provider={settings.ai_provider}, model={settings.ai_model})")
    except Exception:
        # Never print provider exceptions or connection strings containing credentials.
        raise SystemExit("Preflight failed. Check service settings and permissions; no secrets logged.") from None
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
