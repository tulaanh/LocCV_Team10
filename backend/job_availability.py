"""Shared listing and application eligibility, with dates inclusive in Vietnam."""
from datetime import timedelta

from sqlalchemy import and_, or_

from .models import Job, now


def job_today():
    return (now() + timedelta(hours=7)).date()


def expired(job):
    return job.expires_on is not None and job.expires_on < job_today()


def accepts_applications(job):
    return job.is_open and not expired(job)


def eligible_jobs():
    return and_(Job.is_open.is_(True), or_(Job.expires_on.is_(None), Job.expires_on >= job_today()))
