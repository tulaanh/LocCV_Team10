from datetime import timezone

from .models import Analysis, Application, CV, Company, Job
from sqlalchemy import select


def timestamp(value):
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()


def profile(user):
    return {"id": user.id, "email": user.email, "role": user.role, "name": user.name, "phone": user.phone}


def company_data(company):
    return {"id": company.id, "name": company.name, "info": company.info, "location": company.location}


def job_data(job, db):
    company = db.get(Company, job.company_id)
    return {
        "id": job.id, "title": job.title, "company": company.name,
        "companyInfo": company.info, "category": job.category, "location": job.location,
        "salary": job.salary, "mark": "".join(word[0] for word in company.name.split()[:2]).upper(),
        "color": "#e6f6ef", "description": job.description, "requirements": job.requirements,
        "benefits": job.benefits, "skills": job.skills, "experience": job.experience,
        "workingHours": job.working_hours, "weights": job.weights, "revision": job.revision,
        "isOpen": job.is_open, "createdAt": timestamp(job.created_at),
    }


def cv_data(cv):
    return {"id": cv.id, "filename": cv.filename, "createdAt": timestamp(cv.created_at)}


def analysis_data(analysis, revision, candidate_name=None, current_model=None):
    return {
        "id": analysis.id, "applicationId": analysis.application_id, "candidateName": candidate_name, "status": analysis.status,
        "revision": analysis.revision, "stale": analysis.revision != revision,
        "configStale": current_model is not None and analysis.model != current_model,
        "score": analysis.score, "result": analysis.result, "error": analysis.error,
        "semanticScore": analysis.semantic_score,
        "model": analysis.model.split(":", 2)[-1] if analysis.model.startswith("nine_router:") else analysis.model,
        "provider": "nine_router" if analysis.model.startswith("nine_router:") else "gemini",
        "promptVersion": analysis.prompt_version,
        "updatedAt": timestamp(analysis.updated_at),
    }


def application_data(application, db):
    job = db.get(Job, application.job_id)
    cv = db.get(CV, application.cv_id)
    analysis = db.scalar(select(Analysis).where(Analysis.application_id == application.id).order_by(Analysis.created_at.desc()))
    return {
        "id": application.id, "jobId": job.id, "jobTitle": job.title,
        "candidateName": application.candidate_name, "source": application.source,
        "cover": application.cover, "aiConsent": application.ai_consent,
        "status": application.status, "createdAt": timestamp(application.created_at),
        "cv": cv_data(cv), "analysis": analysis_data(analysis, job.revision) if analysis else None,
    }


def paginate(db, statement, convert, page=1, page_size=20):
    from sqlalchemy import func
    total = db.scalar(select(func.count()).select_from(statement.order_by(None).subquery()))
    rows = db.scalars(statement.offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [convert(row) for row in rows], "total": total, "page": page, "pageSize": page_size}
