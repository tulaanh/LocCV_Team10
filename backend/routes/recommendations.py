"""Private career profile and job recommendations for candidates."""
import logging
from time import perf_counter

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy import case, delete

from ..auth import candidate
from ..database import get_db
from ..files import read_cv_upload
from ..models import CareerProfile, Job, RecommendationDismissal
from ..recommendation_worker import conflict_insert
from ..recommendations import (
    MODEL, candidate_embedding_text, content_hash, cv_skills, recommendations, skill_catalog, vector_values,
)
from ..schemas import CareerProfileInput

router = APIRouter(prefix="/api/me")
logger = logging.getLogger("uvicorn.error").getChild("recommendations")


@router.post("/career-onboarding/complete")
def complete_onboarding(user=Depends(candidate), db=Depends(get_db)):
    user.details = {**(user.details or {}), "careerOnboardingPending": False}
    db.commit()
    return {"completed": True}


def profile_for(user, row):
    if row:
        return row.details
    return CareerProfileInput(location=(user.details or {}).get("location", "")).model_dump()


@router.get("/career-profile", response_model=CareerProfileInput)
def get_profile(user=Depends(candidate), db=Depends(get_db)):
    return profile_for(user, db.get(CareerProfile, user.id))


@router.put("/career-profile", response_model=CareerProfileInput)
def save_profile(body: CareerProfileInput, user=Depends(candidate), db=Depends(get_db)):
    details = body.model_dump()
    value = candidate_embedding_text(details, skill_catalog(db)) if body.embeddingAllowed else ""
    fingerprint = content_hash(value) if value else None
    preserve = (CareerProfile.embedding_hash == fingerprint) if fingerprint is not None else False
    fields = dict(details=details, embedding_allowed=body.embeddingAllowed, embedding_hash=fingerprint)
    db.execute(conflict_insert(db, CareerProfile).values(candidate_id=user.id, **fields)
               .on_conflict_do_update(index_elements=["candidate_id"], set_={
                   **fields,
                   "embedding": case((preserve, CareerProfile.embedding), else_=None),
                   "embedding_version": case((preserve, CareerProfile.embedding_version), else_=None),
               }))
    db.commit()
    return details


@router.post("/career-profile/cv-preview", dependencies=[Depends(candidate)])
def preview_cv(file: UploadFile = File(...), db=Depends(get_db)):
    _, _, text = read_cv_upload(file)
    return {"skills": cv_skills(db, text)}


def require_recommendations(request: Request):
    if not request.app.state.settings.recommendations_available:
        raise HTTPException(404, "Gợi ý việc làm chưa được bật.")


@router.get("/job-recommendations", dependencies=[Depends(require_recommendations)])
def list_recommendations(user=Depends(candidate), db=Depends(get_db)):
    started = perf_counter()
    row = db.get(CareerProfile, user.id)
    embedding = (vector_values(row.embedding)
                 if row and row.embedding_allowed and row.embedding_version == MODEL else None)
    personalized, fallback, items = recommendations(db, user, profile_for(user, row), embedding)
    logger.info("recommendations_served duration_ms=%.1f fallback=%s empty=%s personalized=%s",
                (perf_counter() - started) * 1000, fallback, not items, personalized)
    return {"personalized": personalized, "items": items}


@router.put("/job-recommendations/{job_id}/dismissal", dependencies=[Depends(require_recommendations)])
def dismiss(job_id: str, user=Depends(candidate), db=Depends(get_db)):
    if db.get(Job, job_id) is None:
        raise HTTPException(404, "Không tìm thấy việc làm.")
    db.execute(conflict_insert(db, RecommendationDismissal).values(candidate_id=user.id, job_id=job_id)
               .on_conflict_do_nothing(index_elements=["candidate_id", "job_id"]))
    db.commit()
    return {"dismissed": True}


@router.delete("/job-recommendations/{job_id}/dismissal", dependencies=[Depends(require_recommendations)])
def undo_dismissal(job_id: str, user=Depends(candidate), db=Depends(get_db)):
    db.execute(delete(RecommendationDismissal).where(
        RecommendationDismissal.candidate_id == user.id, RecommendationDismissal.job_id == job_id,
    ))
    db.commit()
    return {"dismissed": False}
