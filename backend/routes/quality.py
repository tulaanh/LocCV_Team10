"""Owner-scoped recruitment statistics and human AI verification."""
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..ai import PROMPT_VERSION, redact_contacts
from ..auth import recruiter
from ..database import get_db
from ..models import Analysis, AnalysisReview, Application, CV, now
from ..presenters import timestamp
from ..rubric import RECOMMENDATIONS
from ..schemas import ReviewInput
from .jobs import owned_job

router = APIRouter(prefix="/api")


def review_data(review):
    return {"verdict": review.verdict, "humanRecommendation": review.human_recommendation,
            "note": review.note, "updatedAt": timestamp(review.updated_at)} if review else None


def owned_analysis(db, analysis_id, user):
    analysis = db.get(Analysis, analysis_id)
    if analysis is None:
        raise HTTPException(404, "Không tìm thấy phân tích.")
    owned_job(db, analysis.job_id, user)
    return analysis


@router.get("/analyses/{analysis_id}/verification")
def verification(analysis_id: str, user=Depends(recruiter), db=Depends(get_db)):
    analysis = owned_analysis(db, analysis_id, user)
    application = db.get(Application, analysis.application_id)
    cv = db.get(CV, application.cv_id)
    return {"cvText": redact_contacts(cv.text), "snapshot": analysis.snapshot,
            "review": review_data(db.get(AnalysisReview, analysis_id))}


@router.put("/analyses/{analysis_id}/review")
def save_review(analysis_id: str, body: ReviewInput, user=Depends(recruiter), db=Depends(get_db)):
    analysis = owned_analysis(db, analysis_id, user)
    if analysis.status != "completed":
        raise HTTPException(409, "Chỉ đối chiếu khi phân tích đã hoàn tất.")
    review = db.get(AnalysisReview, analysis_id)
    if review is None:
        review = AnalysisReview(analysis_id=analysis_id)
        db.add(review)
    review.reviewer_id, review.verdict = user.id, body.verdict
    review.human_recommendation, review.human_score, review.note, review.updated_at = body.humanRecommendation, None, body.note, now()
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Đối chiếu vừa được cập nhật ở phiên khác. Hãy mở lại kết quả trước khi lưu.") from None
    return review_data(review)


@router.get("/jobs/{job_id}/insights")
def insights(job_id: str, request: Request, user=Depends(recruiter), db=Depends(get_db)):
    job = owned_job(db, job_id, user)
    applications = db.execute(
        select(Application.status, func.count(), func.count().filter(Application.ai_consent.is_(False)))
        .where(Application.job_id == job_id)
        .group_by(Application.status)
    ).all()
    counts = {status: count for status, count, _ in applications}
    statuses = {key: counts.get(key, 0) for key in ("received", "reviewing", "shortlisted", "hired", "rejected")}
    manual = sum(manual_count for _, _, manual_count in applications)
    current = [Analysis.job_id == job_id, Analysis.revision == job.revision,
               Analysis.model == request.app.state.settings.analysis_model,
               Analysis.prompt_version == PROMPT_VERSION, Analysis.status == "completed"]
    analyses = db.execute(
        select(
            Analysis.recommendation,
            func.count().label("completed"),
            func.count(AnalysisReview.analysis_id).label("reviewed"),
            func.count().filter(AnalysisReview.verdict == "agree").label("agreed"),
            func.count().filter(AnalysisReview.verdict == "disagree").label("disagreements"),
            func.count().filter(AnalysisReview.verdict == "uncertain").label("uncertain"),
        )
        .outerjoin(AnalysisReview, Analysis.id == AnalysisReview.analysis_id)
        .where(*current)
        .group_by(Analysis.recommendation)
    ).all()
    rec_grouped = {row.recommendation: row.completed for row in analyses}
    recommendations = {rec: rec_grouped.get(rec, 0) for rec in RECOMMENDATIONS}
    agreed = sum(row.agreed for row in analyses)
    disagreements = sum(row.disagreements for row in analyses)
    uncertain = sum(row.uncertain for row in analyses)
    decided = agreed + disagreements
    return {"total": sum(statuses.values()), "statuses": statuses, "manualOnly": manual,
            "completed": sum(rec_grouped.values()), "recommendations": recommendations,
            "reviewed": sum(row.reviewed for row in analyses),
            "agreed": agreed, "disagreements": disagreements, "uncertain": uncertain,
            "agreementRate": round(agreed * 100 / decided, 1) if decided else None}
