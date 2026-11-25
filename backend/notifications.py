"""Create recruiter inbox entries in the caller's transaction."""
from .models import Company, RecruiterNotification


def notify_recruiter(db, application, job, kind):
    company = db.get(Company, job.company_id)
    db.add(RecruiterNotification(recipient_id=company.owner_id, application_id=application.id,
                                 job_id=job.id, job_title=job.title,
                                 candidate_name=application.candidate_name, kind=kind))
