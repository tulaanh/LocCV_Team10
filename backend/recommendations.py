"""Deterministic candidate ranking and local skill extraction."""
from collections import Counter
from dataclasses import dataclass
from datetime import timezone
from hashlib import sha256
import heapq
import math
import re

import numpy as np
from sqlalchemy import and_, func, select
from sqlalchemy.orm import load_only

from .criteria import text_key
from .criterion_embeddings import DIMENSIONS, MODEL_VERSION
from .job_availability import eligible_jobs
from .models import (
    Application, Company, CriterionSuggestionIndex, Job, JobRecommendationVector,
    RecommendationDismissal, SavedJob, now,
)
from .presenters import job_card_data

LIMIT = 8
INDUSTRIES = ("Kinh doanh", "Marketing", "Công nghệ thông tin", "Nhân sự", "Kế toán", "Thiết kế")
MODEL = f"{MODEL_VERSION}:recommendations-v1"
SKILL_NAMES = (
    "JavaScript", "TypeScript", "React", "Node.js", "Vue", "Python", "Java", "Go", "SQL",
    "C++", "C#", ".NET", "Git", "Docker", "AWS", "Excel", "Figma", "SEO", "HTML", "CSS",
)
ALIASES = {
    "js": "JavaScript", "ts": "TypeScript", "react.js": "React", "reactjs": "React",
    "node": "Node.js", "nodejs": "Node.js", "vue.js": "Vue", "vuejs": "Vue",
}
SKILL_TOKEN = re.compile(r"\.?\w+(?:[./-]\w+)*(?:\+\+|#)?")
ROLE_TOKEN = re.compile(r"\w+")


def skill_catalog(db):
    """Use canonical labels from the imported corpus, with a small built-in base."""
    catalog = {text_key(name): name for name in SKILL_NAMES}
    for items in db.scalars(select(CriterionSuggestionIndex.items).order_by(CriterionSuggestionIndex.industry)):
        for item in items or ():
            name = item.get("skillName")
            if item.get("category") != "skills" or not name or len(name) > 100:
                continue
            catalog.setdefault(text_key(name), name)
            for alias in item.get("aliases") or ():
                if isinstance(alias, str) and alias.strip():
                    catalog.setdefault(text_key(alias), name)
    catalog.update(ALIASES)
    return catalog


def skill_key(value, catalog):
    key = text_key(value)
    return text_key(catalog.get(key, key))


def cv_skills(db, text):
    catalog = skill_catalog(db)
    for skills in db.scalars(select(Job.skills).where(eligible_jobs())):
        for skill in skills or ():
            if 1 <= len(skill) <= 100:
                catalog.setdefault(text_key(skill), skill)
    # Ignore sentence punctuation while keeping names like C++, .NET and Node.js intact.
    tokens_by_skill = {
        tuple(SKILL_TOKEN.findall(key)): name for key, name in catalog.items()
        if key and SKILL_TOKEN.findall(key)
    }
    lengths = sorted({len(tokens) for tokens in tokens_by_skill}, reverse=True)
    found = {}
    for line in text.splitlines():
        tokens = SKILL_TOKEN.findall(text_key(line))
        index = 0
        while index < len(tokens):
            match = next(((width, tokens_by_skill[window]) for width in lengths
                          if (window := tuple(tokens[index:index + width])) in tokens_by_skill
                          and len(window) == width), None)
            if match:
                width, name = match
                found.setdefault(skill_key(name, catalog), name)
                index += width
            else:
                index += 1
            if len(found) >= 50:
                return list(found.values())
    return list(found.values())


def candidate_embedding_text(profile, catalog):
    # Only trusted labels, never raw CV/profile text, enter the candidate embedding.
    skills = sorted({catalog[text_key(skill)] for skill in profile["skills"] if text_key(skill) in catalog})
    categories = {text_key(name): name for name in INDUSTRIES}
    category = categories.get(text_key(profile["industry"]))
    years = profile.get("experienceYears")
    experience = None if years is None else (
        "Mới bắt đầu" if years == 0 else "1–2 năm" if years < 3 else "3–5 năm" if years < 6 else "Từ 6 năm"
    )
    return "\n".join(filter(None, [", ".join(skills), category, experience]))


def job_embedding_text(job):
    return "\n".join([job.title, job.category, ", ".join(job.skills), job.experience,
                      *job.requirements, *job.description])[:6000]


def content_hash(text):
    return sha256(text.encode()).hexdigest()


def matching_vector():
    return and_(
        JobRecommendationVector.job_id == Job.id,
        JobRecommendationVector.version == MODEL,
        JobRecommendationVector.source_key.is_not_distinct_from(Job.recommendation_key),
    )


def vector_values(vector):
    if vector is None or len(vector) != DIMENSIONS * 4:
        return None
    values = np.frombuffer(vector, dtype="<f4")
    return values if np.isfinite(values).all() else None


def role_overlap(target_role, job_title):
    terms = set(ROLE_TOKEN.findall(text_key(target_role)))
    title = set(ROLE_TOKEN.findall(text_key(job_title)))
    return len(terms & title) / len(terms) if terms else None


def average(values):
    usable = [value for value in values if value is not None]
    return sum(usable) / len(usable) if usable else None


def skills_by_key(skills, catalog):
    return {skill_key(skill, catalog): skill for skill in reversed(skills) if skill.strip()}


def preference_score(location, mode, salary, region, preferred_mode, expected_salary):
    return average([
        location if location is not None else 0.5 if region else None,
        mode if mode is not None else 0.5 if preferred_mode else None,
        salary if salary is not None else 0.5 if expected_salary is not None else None,
    ])


def salary_fit(job, expected):
    if expected is None:
        return None
    if job.salary_max is not None:
        return float(job.salary_max >= expected)
    if job.salary_min is not None and job.salary_min >= expected:
        return 1.0
    return None


@dataclass(frozen=True)
class JobSignals:
    category: str
    skills: frozenset[str]


def behavior_score(job, history):
    if not history:
        return None
    def similarity(previous):
        common = previous.skills & job.skills
        overlap = len(common) / len(previous.skills | job.skills) if common else 0
        return 0.45 * (previous.category == job.category) + 0.55 * overlap

    return max(weight * similarity(previous) for previous, weight in history)


def recommendation_history(db, user_id, catalog):
    submitted = select(Application.job_id).where(
        Application.candidate_id == user_id, Application.source == "website",
    )
    saved = select(SavedJob.job_id).where(SavedJob.user_id == user_id)
    histories = []
    for query, weight in ((submitted, 1.0), (saved, 0.7)):
        rows = db.execute(select(Job.category, Job.skills).where(Job.id.in_(query))
                          .order_by(Job.created_at.desc(), Job.id).limit(30))
        histories.extend((JobSignals(text_key(category), frozenset(skills_by_key(skills, catalog))), weight)
                         for category, skills in rows)
    return submitted, histories


def reason_for(job, matched, coverage, role, category, location, mode, salary, behavior, semantic):
    if matched:
        return f"Khớp {len(matched)}/{coverage} kỹ năng được liệt kê: {', '.join(matched[:3])}."
    if role is not None and role >= 0.5:
        return "Tên vị trí gần với công việc bạn đang tìm."
    if category:
        return f"Thuộc ngành bạn quan tâm: {job.category}."
    if location:
        return f"Phù hợp khu vực bạn chọn: {job.location}."
    if mode:
        return "Phù hợp hình thức làm việc bạn chọn."
    if salary:
        return "Khoảng lương được đăng có thể đáp ứng mức bạn kỳ vọng."
    if behavior:
        return "Có ngành nghề hoặc kỹ năng tương tự việc bạn đã lưu hoặc ứng tuyển."
    if semantic is not None and semantic >= 0.5:
        return "Mô tả công việc có nội dung gần với thông tin nghề nghiệp bạn đã xác nhận."
    return "Tin còn nhận hồ sơ."


def recommendations(db, user, profile, embedding=None):
    catalog = skill_catalog(db)
    owned = skills_by_key(profile["skills"], catalog)
    industry = text_key(profile["industry"])
    regions = {text_key(part) for part in profile["location"].split(",") if text_key(part)}
    preferred_mode = profile["workMode"]
    submitted, history = recommendation_history(db, user.id, catalog)
    personalized = bool(owned or industry or regions or preferred_mode or profile["targetRole"]
                        or profile["salaryExpectation"] is not None or history or embedding is not None)
    dismissed = select(RecommendationDismissal.job_id).where(RecommendationDismissal.candidate_id == user.id)
    eligible = (eligible_jobs(), ~Job.id.in_(submitted), ~Job.id.in_(dismissed))
    cards = select(Job, Company).join(Company).options(
        load_only(Job.id, Job.title, Job.category, Job.location, Job.salary, Job.skills, Job.created_at,
                  Job.is_open, Job.work_mode, Job.salary_min, Job.salary_max, Job.expires_on),
        load_only(Company.name),
    )
    if not personalized:
        rows = db.execute(cards.where(*eligible)
                          .order_by(Job.created_at.desc(), Job.id).limit(LIMIT))
        return False, True, [{
            "job": job_card_data(job, company), "reason": "Tin mới còn nhận hồ sơ.", "skillCoverage": None,
            "matchedSkills": [], "unconfirmedSkills": [], "exploration": False,
        } for job, company in rows]

    competition = (select(Application.job_id, func.count(Application.candidate_id.distinct()).label("total"))
                   .where(Application.source == "website").group_by(Application.job_id).subquery())
    statement = (cards.add_columns(JobRecommendationVector.embedding, competition.c.total)
                 .outerjoin(JobRecommendationVector, matching_vector())
                 .outerjoin(competition, competition.c.job_id == Job.id)
                 .where(*eligible).execution_options(yield_per=128))
    top, exploration = [], {}
    current_time = now()
    semantic_count = 0
    for job, company, job_embedding, applicants in db.execute(statement):
        required = skills_by_key(job.skills, catalog)
        matched = [label for key, label in required.items() if key in owned]
        coverage = len(matched) / len(required) if required and owned else None
        role = role_overlap(profile["targetRole"], job.title)
        category = float(industry == text_key(job.category)) if industry else None
        location = float(text_key(job.location) in regions) if regions and job.work_mode != "remote" else None
        mode = float(preferred_mode == job.work_mode) if preferred_mode and job.work_mode else None
        salary = salary_fit(job, profile["salaryExpectation"])
        behavior = behavior_score(JobSignals(text_key(job.category), frozenset(required)), history)
        job_vector = vector_values(job_embedding) if embedding is not None else None
        semantic = float(np.clip(embedding @ job_vector, 0, 1)) if job_vector is not None else None
        semantic_count += semantic is not None
        recency = job.created_at if job.created_at.tzinfo else job.created_at.replace(tzinfo=timezone.utc)
        freshness = math.exp(-max((current_time - recency).total_seconds(), 0) / (30 * 86400))
        preferences = preference_score(location, mode, salary, regions, preferred_mode, profile["salaryExpectation"])
        signals = {
            40: semantic if semantic is not None else average([role, category, coverage]),
            30: coverage, 15: preferences, 10: behavior, 5: freshness,
        }
        ranking = (sum(weight * value for weight, value in signals.items() if value is not None)
                   / sum(weight for weight, value in signals.items() if value is not None)
                   - min(0.04, math.log1p(applicants or 0) * 0.008))
        item = {
            "job": job_card_data(job, company),
            "reason": reason_for(job, matched, len(required), role, category, location, mode, salary, behavior, semantic),
            "skillCoverage": round(coverage * 100) if coverage is not None else None,
            "matchedSkills": matched,
            "unconfirmedSkills": [label for key, label in required.items() if key not in owned],
            "exploration": False,
        }
        entry = (ranking, recency, job.id, item)
        pools = (top, exploration.setdefault(text_key(job.category), [])) if matched else (top,)
        for pool in pools:
            if len(pool) < LIMIT:
                heapq.heappush(pool, entry)
            else:
                heapq.heappushpop(pool, entry)

    ranked = sorted(top, reverse=True)
    if len(ranked) == LIMIT:
        reference = industry or text_key(ranked[0][3]["job"]["category"])
        displayed = {entry[2] for entry in ranked[:-1]}
        alternatives = [entry for category, pool in exploration.items() if category != reference
                        for entry in pool if entry[2] not in displayed]
        if alternatives:
            ranked[-1] = max(alternatives)
            ranked[-1][3]["exploration"] = True
    return True, not bool(semantic_count), [entry[3] for entry in ranked]
