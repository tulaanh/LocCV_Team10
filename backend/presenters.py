from datetime import timezone

from .ai import PROMPT_VERSION
from .job_availability import accepts_applications, expired
from .models import Analysis, Application, CV, Company, Job
from .rubric import derive_criteria, evaluate_screening
from sqlalchemy import select
from sqlalchemy import func
from sqlalchemy.orm import load_only, defer


MANUAL_REVIEW_MESSAGE = "AI chưa tạo được phiếu sàng lọc đủ điều kiện kiểm chứng. Hãy xem CV gốc và đối chiếu theo yêu cầu tuyển dụng."


def timestamp(value):
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()


def profile(user):
    details = user.details or {}
    return {"id": user.id, "email": user.email, "role": user.role, "name": user.name, "phone": user.phone,
            "careerOnboardingPending": details.get("careerOnboardingPending", False),
            **{key: details.get(key, "") for key in ("headline", "location", "bio")}}


def company_data(company):
    details = company.details or {}
    return {"id": company.id, "name": company.name, "info": company.info, "location": company.location,
            **{key: details.get(key, "") for key in ("industry", "size", "website", "address", "contactEmail", "contactPhone")}}


def job_card_data(job, company):
    return {
        "id": job.id, "title": job.title, "company": company.name,
        "category": job.category, "location": job.location, "salary": job.salary,
        "mark": "".join(word[0] for word in company.name.split()[:2]).upper(),
        "color": "#e6f6ef", "skills": job.skills, "isOpen": job.is_open,
        "workMode": job.work_mode, "salaryMin": job.salary_min, "salaryMax": job.salary_max,
        "expiresOn": job.expires_on.isoformat() if job.expires_on else None,
        "isExpired": expired(job), "acceptingApplications": accepts_applications(job),
    }


def job_data(job, db, company=None):
    company = company or db.get(Company, job.company_id)
    criteria, criteria_source = derive_criteria(job)
    return {
        **job_card_data(job, company),
        "companyInfo": company.info, "companyProfile": company_data(company),
        "description": job.description, "requirements": job.requirements,
        "benefits": job.benefits, "experience": job.experience,
        "workingHours": job.working_hours, "weights": job.weights, "revision": job.revision,
        "createdAt": timestamp(job.created_at),
        "rubric": job.rubric, "rubricConfirmed": job.rubric_confirmed,
        "criteria": criteria, "criteriaSource": criteria_source,
    }


def cv_data(cv):
    return {"id": cv.id, "filename": cv.filename, "createdAt": timestamp(cv.created_at),
            "discoverable": cv.discoverable}


def analysis_data(analysis, revision, candidate_name=None, include_debug=False, current_model=None,
                  application_status=None, cv_id=None):
    snapshot = analysis.snapshot or {}
    criteria = snapshot.get("criteria") or snapshot.get("rubric") or []
    criteria_source = snapshot.get("criteriaSource") or ("recruiter_confirmed" if snapshot.get("rubric") else "auto_from_jd")
    screening_summary = None
    recommendation = analysis.recommendation
    manual_review = analysis.status == "failed"
    if analysis.status == "completed" and analysis.result and criteria and analysis.result.get("requirementMatches"):
        try:
            evaluated = evaluate_screening(analysis.result["requirementMatches"], criteria)
            recommendation = recommendation or evaluated["recommendation"]
            screening_summary = evaluated["summary"]
        except ValueError:
            screening_summary = None
    return {
        "id": analysis.id, "applicationId": analysis.application_id, "candidateName": candidate_name, "status": analysis.status,
        **({"applicationStatus": application_status} if application_status is not None else {}),
        **({"cvId": cv_id} if cv_id is not None else {}),
        "revision": analysis.revision, "stale": (analysis.revision != revision or analysis.prompt_version != PROMPT_VERSION
                                                 or (current_model is not None and analysis.model != current_model)),
        "configStale": current_model is not None and analysis.model != current_model,
        "recommendation": None if manual_review else recommendation,
        "screeningSummary": screening_summary,
        "result": None if manual_review else analysis.result, "error": analysis.error,
        "manualReview": {"message": MANUAL_REVIEW_MESSAGE} if manual_review else None,
        **({"debugOutput": analysis.debug_output} if include_debug else {}),
        "model": analysis.model.split(":", 2)[-1] if analysis.model.startswith("nine_router:") else analysis.model,
        "provider": "nine_router" if analysis.model.startswith("nine_router:") else "gemini",
        "promptVersion": analysis.prompt_version,
        "rubric": snapshot.get("rubric") or (criteria if criteria_source == "recruiter_confirmed" else []),
        "criteria": criteria,
        "criteriaSource": criteria_source,
        "updatedAt": timestamp(analysis.updated_at),
    }


def application_data(application, db, settings=None, related=None):
    job = related["jobs"][application.job_id] if related is not None else db.get(Job, application.job_id)
    cv = related["cvs"][application.cv_id] if related is not None else db.get(CV, application.cv_id)
    analysis = related["analyses"].get(application.id) if related is not None else db.scalar(select(Analysis).where(Analysis.application_id == application.id).order_by(Analysis.created_at.desc(), Analysis.id.desc()))
    return {
        "id": application.id, "jobId": job.id, "jobTitle": job.title,
        "candidateName": application.candidate_name, "source": application.source,
        "cover": application.cover, "aiConsent": application.ai_consent,
        "status": application.status, "createdAt": timestamp(application.created_at),
        "cv": cv_data(cv), "analysis": analysis_data(analysis, job.revision, current_model=settings.analysis_model if settings else None) if analysis else None,
    }


def paginate(db, statement, convert, page=1, page_size=20, batch_convert=None):
    from sqlalchemy import func
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery()))
    rows = db.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": batch_convert(rows) if batch_convert else [convert(row) for row in rows], "total": total, "page": page, "pageSize": page_size}


def paginate_jobs(db, statement, page=1, page_size=20):
    statement = statement.join(Company)
    count = select(func.count()).select_from(statement.order_by(None).subquery())
    rows = db.execute(
        statement.add_columns(Company, count.scalar_subquery())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    if rows:
        total = rows[0][2]
    else:
        # An out-of-range page has no row carrying the count.
        total = db.scalar(count) if page > 1 else 0
    return {
        "items": [job_data(job, db, company) for job, company, _ in rows],
        "total": total,
        "page": page,
        "pageSize": page_size,
    }


def paginate_applications(db, statement, settings, page=1, page_size=20):
    def convert(rows):
        if not rows:
            return []
        ids = [row.id for row in rows]
        jobs = {row.id: row for row in db.scalars(select(Job).options(load_only(Job.id, Job.title, Job.revision)).where(Job.id.in_({item.job_id for item in rows}))).all()}
        cvs = {row.id: row for row in db.scalars(select(CV).options(
            load_only(CV.id, CV.filename, CV.created_at, CV.discoverable)
        ).where(CV.id.in_({item.cv_id for item in rows}))).all()}
        latest = select(Analysis.id, func.row_number().over(partition_by=Analysis.application_id, order_by=(Analysis.created_at.desc(), Analysis.id.desc())).label("position")).where(Analysis.application_id.in_(ids)).subquery()
        analyses = {row.application_id: row for row in db.scalars(select(Analysis).options(defer(Analysis.debug_output)).join(latest, Analysis.id == latest.c.id).where(latest.c.position == 1)).all()}
        related = {"jobs": jobs, "cvs": cvs, "analyses": analyses}
        return [application_data(row, db, settings, related) for row in rows]
    return paginate(db, statement, None, page, page_size, batch_convert=convert)
