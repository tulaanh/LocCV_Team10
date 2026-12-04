"""Build and search the precomputed job-criteria index."""
import argparse
from collections import Counter, defaultdict
from contextlib import closing
import json
import logging
from pathlib import Path
import re
import sqlite3
import sys
from unicodedata import normalize

import httpx
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import delete, text
from sqlalchemy.exc import SQLAlchemyError

from .config import Settings
from .criterion_embeddings import DIMENSIONS, MODEL_NAME, MODEL_VERSION, CriterionEmbedder, unit_vectors
from .database import make_database
from .job_skills import skill_key, skill_pattern, spellings
from .models import CriterionSuggestionIndex
from .rubric import requirement_rules
from .schemas import (
    CriterionId, CriterionImportance, CriterionSuggestionInput, CriterionSuggestionResult,
    Input, JDLine, JobDraftInput, JobDraftReference, JobRequirementExample, JobRequirementExamples, RubricRequirement,
    SkillRequirementExample, SkillSuggestion, SkillSuggestionResult,
)

RESULT_LIMIT = 8
SKILL_LIMIT = 10
EXCERPT_LIMIT = 400
DRAFT_REFERENCE_LIMIT = 3
DRAFT_SECTION_LIMIT = 1200
ROLE_NAME = re.compile(r"^[\w /.+#-]+ (?:developer|engineer|architect|administrator|specialist|analyst|manager)$", re.IGNORECASE)
REQUIREMENT_BREAK = re.compile(
    r"\r?\n+\s*(?:[-–•]\s*)?|[•●▪]\s*|[-–]\s+(?=[^\W\d_])"
    r"|(?<=[.!?;])\s+(?=[^\W\d_])|(?<=[^\W\d_][.!?])(?=[A-ZÀ-ỸĐ][a-zà-ỹđ])"
)
LOGGER = logging.getLogger(__name__)
STALE_INDEX = "Cần nạp lại dữ liệu gợi ý bằng mô hình Jina v3."
SOURCE_INDUSTRIES = {
    "INFORMATION-TECHNOLOGY": "Công nghệ thông tin",
    "BUSINESS-DEVELOPMENT": "Kinh doanh",
    "SALES": "Kinh doanh",
    "FINANCE": "Kế toán",
    "HR": "Nhân sự",
}


def text_key(value: str) -> str:
    return normalize("NFC", " ".join(value.split()).lower())


class CorpusCriterion(RubricRequirement):
    importance: CriterionImportance = "preferred"
    full: str | None = Field(default=None, min_length=10, max_length=1000)
    partial: str | None = Field(default=None, min_length=10, max_length=1000)
    skillName: str | None = Field(default=None, min_length=1, max_length=200)

    def rubric_row(self) -> dict:
        full, partial = requirement_rules(self.text)
        row = self.model_dump(exclude={"skillName"})
        row.update(full=self.full or full[:1000], partial=self.partial or partial[:1000])
        return row


class CorpusJob(Input):
    id: str = Field(min_length=1, max_length=200)
    category: str = Field(min_length=1, max_length=120)
    criterionIds: list[CriterionId]
    title: str = Field(default="", max_length=200)
    description: list[JDLine] = Field(default_factory=list, max_length=30)


class CriterionCorpus(Input):
    criteria: list[CorpusCriterion] = Field(min_length=1)
    jobs: list[CorpusJob] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_references(self):
        criterion_ids = {criterion.id for criterion in self.criteria}
        if len(criterion_ids) != len(self.criteria):
            raise ValueError("Mã tiêu chí trong nguồn phải duy nhất.")
        if len({text_key(criterion.text) for criterion in self.criteria}) != len(self.criteria):
            raise ValueError("Tiêu chí trùng nội dung cần dùng chung một mã.")
        skill_names = [text_key(criterion.skillName or criterion.text) for criterion in self.criteria if criterion.category == "skills"]
        if len(set(skill_names)) != len(skill_names):
            raise ValueError("Kỹ năng trùng tên cần dùng chung một mã.")
        if len({job.id for job in self.jobs}) != len(self.jobs):
            raise ValueError("Mã tin trong nguồn phải duy nhất.")
        referenced_ids = {criterion_id for job in self.jobs for criterion_id in job.criterionIds}
        if unknown := sorted(referenced_ids - criterion_ids):
            raise ValueError(f"Tin tham chiếu mã tiêu chí chưa khai báo: {', '.join(unknown)}")
        if not referenced_ids:
            raise ValueError("Nguồn cần ít nhất một tin có tiêu chí.")
        return self


class TopCVJob(BaseModel):
    job_id: str = Field(min_length=1, max_length=200)
    job_title: str = Field(max_length=500)
    description: str = ""
    requirements: str


class TopCVCorpus(BaseModel):
    jobs: list[TopCVJob] = Field(min_length=1)


def index_vectors(passages: list[str], embedder: CriterionEmbedder) -> bytes:
    import numpy as np

    batch_size = 8
    result = bytearray()
    for start in range(0, len(passages), batch_size):
        batch = passages[start:start + batch_size]
        embedded = np.asarray(embedder.embed(batch, query=False), dtype="<f4")
        if embedded.shape != (len(batch), DIMENSIONS) or not np.isfinite(embedded).all():
            raise ValueError("Embedding trong bộ dữ liệu gợi ý không hợp lệ.")
        result.extend(embedded.tobytes())
    return bytes(result)


def replace_index(sessions, corpus: CriterionCorpus, embedder: CriterionEmbedder) -> int:
    counts = defaultdict(Counter)
    totals = Counter()
    jobs_by_industry = defaultdict(list)
    for job in corpus.jobs:
        industry = text_key(job.category)
        totals[industry] += 1
        counts[industry].update(set(job.criterionIds))
        if job.description:
            jobs_by_industry[industry].append(job)

    used_ids = {criterion_id for industry_counts in counts.values() for criterion_id in industry_counts}
    criteria = {item.id: item for item in corpus.criteria if item.id in used_ids}
    ids = sorted(criteria)
    encoded = memoryview(index_vectors([criteria[id_].text for id_ in ids], embedder))
    vector_size = DIMENSIONS * 4
    vectors = {id_: encoded[position * vector_size:(position + 1) * vector_size] for position, id_ in enumerate(ids)}

    rows = []
    for industry, total in totals.items():
        industry_ids = sorted(counts[industry])
        jobs = sorted(jobs_by_industry[industry], key=lambda job: job.id)
        rows.append(CriterionSuggestionIndex(
            industry=industry,
            total_jobs=total,
            model_version=MODEL_VERSION,
            items=[
                {**criteria[id_].rubric_row(), "skillName": criteria[id_].skillName, "jobCount": counts[industry][id_]}
                for id_ in industry_ids
            ],
            vectors=b"".join(vectors[id_] for id_ in industry_ids),
            job_items=[{"id": job.id, "criterionIds": sorted(set(job.criterionIds))} for job in jobs],
            job_vectors=index_vectors(["\n".join(filter(None, [job.title, *job.description])) for job in jobs], embedder),
        ))
    publish_index(sessions, rows)
    return len(rows)


def publish_index(sessions, rows: list[CriterionSuggestionIndex]):
    with sessions.begin() as db:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("LOCK TABLE criterion_suggestion_indexes IN SHARE ROW EXCLUSIVE MODE"))
        db.execute(delete(CriterionSuggestionIndex))
        db.add_all(rows)


def import_jina_index(sessions, path: Path, topcv_path: Path | None = None) -> tuple[int, int, int]:
    """Copy a 9router Jina v3 snapshot without re-embedding source texts."""
    import numpy as np

    topcv_jobs = {}
    if topcv_path:
        corpus = TopCVCorpus.model_validate_json(topcv_path.read_text(encoding="utf-8-sig"))
        for job in corpus.jobs:
            if job.job_id in topcv_jobs:
                raise ValueError(f"Mã JD TopCV bị trùng: {job.job_id}")
            topcv_jobs[job.job_id] = {
                "title": " ".join(job.job_title.split()) or job.job_id,
                "description": normalize("NFC", job.description.strip()),
                "requirements": normalize("NFC", job.requirements.strip()),
            }

    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as source:
        source.row_factory = sqlite3.Row
        source.execute("BEGIN")
        tables = {row[0] for row in source.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if {"canonical_skills", "job_canonical_skills"}.issubset(tables):
            skills_table, links_table = "canonical_skills", "job_canonical_skills"
        else:
            skills_table, links_table = "skills", "job_skills"
        columns = {row["name"] for row in source.execute("SELECT name FROM pragma_table_info(?)", (skills_table,))}
        aliases_column = ", aliases_json" if topcv_jobs and "aliases_json" in columns else ""
        skill_rows = source.execute(
            f"SELECT id, skill_text, model_name, dim, embedding{aliases_column} FROM {skills_table} ORDER BY id"
        ).fetchall()
        job_rows = source.execute("SELECT job_id, category, model_name, dim, embedding FROM jobs ORDER BY job_id").fetchall()
        links = source.execute(f"SELECT job_id, skill_id FROM {links_table}").fetchall()

    if not skill_rows or not job_rows or not links:
        raise ValueError("Tệp Jina cần có JD, kỹ năng và liên kết giữa hai bảng.")

    def normalized_vectors(rows):
        if any(row["model_name"] != MODEL_NAME or row["dim"] != DIMENSIONS
               or not isinstance(row["embedding"], bytes) or len(row["embedding"]) != DIMENSIONS * 4 for row in rows):
            raise ValueError("Tệp phải dùng đồng nhất jina-embeddings-v3 với vector 1024 chiều.")
        return unit_vectors([np.frombuffer(row["embedding"], dtype="<f4") for row in rows], len(rows))

    skill_vectors = normalized_vectors(skill_rows)
    job_vectors = normalized_vectors(job_rows)
    catalog = {}
    for position, row in enumerate(skill_rows):
        skill_id = f"jina-skill-{row['id']}"
        name = " ".join(normalize("NFC", row["skill_text"]).split())
        criterion = CorpusCriterion(id=skill_id, text=f"Kỹ năng {name}", skillName=name)
        item = {**criterion.rubric_row(), "skillName": name}
        if aliases_column and row["aliases_json"]:
            aliases = json.loads(row["aliases_json"])
            if not isinstance(aliases, list) or any(not isinstance(alias, str) for alias in aliases):
                raise ValueError("Tên tương đương của kỹ năng Jina phải là danh sách văn bản.")
            if aliases:
                item["aliases"] = aliases
        catalog[row["id"]] = (position, skill_id, item)

    known_jobs = {row["job_id"] for row in job_rows}
    if unknown := sorted(topcv_jobs.keys() - known_jobs):
        raise ValueError(f"Mã JD TopCV không có trong nguồn Jina: {', '.join(unknown[:5])}")
    ids_by_job = defaultdict(set)
    for job_id, skill_id in links:
        if job_id not in known_jobs or skill_id not in catalog:
            raise ValueError("Tệp Jina có liên kết JD hoặc kỹ năng không tồn tại.")
        ids_by_job[job_id].add(skill_id)

    grouped = defaultdict(list)
    for position, row in enumerate(job_rows):
        category = row["category"].strip()
        industry = text_key(SOURCE_INDUSTRIES.get(category.upper(), category))
        if not industry or len(industry) > 240:
            raise ValueError("Tệp Jina có ngành nghề không hợp lệ.")
        grouped[industry].append((position, row["job_id"]))

    rows = []
    for industry, jobs in grouped.items():
        counts = Counter(skill_id for _, job_id in jobs for skill_id in ids_by_job[job_id])
        ordered = sorted(counts)
        rows.append(CriterionSuggestionIndex(
            industry=industry,
            total_jobs=len(jobs),
            model_version=MODEL_VERSION,
            items=[
                {**catalog[skill_id][2], "jobCount": counts[skill_id]}
                for skill_id in ordered
            ],
            vectors=skill_vectors[[catalog[skill_id][0] for skill_id in ordered]].astype("<f4", copy=False).tobytes(),
            job_items=[
                {
                    "id": job_id, "criterionIds": sorted(catalog[skill_id][1] for skill_id in ids_by_job[job_id]),
                    **({"topcv": topcv_jobs[job_id]} if job_id in topcv_jobs else {}),
                }
                for _, job_id in jobs
            ],
            job_vectors=job_vectors[[position for position, _ in jobs]].astype("<f4", copy=False).tobytes(),
        ))
    publish_index(sessions, rows)
    return len(rows), len(job_rows), len({skill_id for skill_ids in ids_by_job.values() for skill_id in skill_ids})


class CriteriaUnavailable(Exception):
    pass


def query_embedding(query: str, embedder: CriterionEmbedder):
    try:
        embedding, = embedder.embed([query], query=True)
        return embedding
    except Exception as error:
        LOGGER.warning("Criterion embedding unavailable (%s).", type(error).__name__)
        raise CriteriaUnavailable from None


def index_scores(vectors: bytes, count: int, embedding):
    import numpy as np

    matrix = np.frombuffer(vectors, dtype="<f4").reshape(count, DIMENSIONS)
    return np.clip(matrix @ embedding, -1, 1)


def suggest_criteria(index: CriterionSuggestionIndex | None, body: CriterionSuggestionInput,
                     embedder: CriterionEmbedder, min_similarity: float) -> CriterionSuggestionResult:
    if index is None or not index.items:
        return CriterionSuggestionResult(status="no_data", totalJobs=index.total_jobs if index else 0)

    if index.model_version != MODEL_VERSION or len(index.vectors) != len(index.items) * DIMENSIONS * 4:
        LOGGER.warning("Criterion suggestion index needs to be rebuilt.")
        raise CriteriaUnavailable(STALE_INDEX)
    excluded = {text_key(value) for value in body.existingTexts}
    eligible = [(position, item) for position, item in enumerate(index.items) if text_key(item["text"]) not in excluded]
    if not eligible:
        return CriterionSuggestionResult(status="no_matches", totalJobs=index.total_jobs)

    # Keep the title and the job description first when reaching the model's token limit.
    query = "\n".join(filter(None, [body.title, *body.description, *body.requirements, *body.skills, body.experience]))
    similarities = index_scores(index.vectors, len(index.items), query_embedding(query, embedder))
    ranked = []
    for position, item in eligible:
        similarity = float(similarities[position])
        if similarity < min_similarity:
            continue
        relevance = (similarity - min_similarity) / (1 - min_similarity)
        frequency = item["jobCount"] / index.total_jobs
        score = 0.70 * relevance + 0.30 * frequency
        ranked.append((score, similarity, item))
    ranked.sort(key=lambda result: (-result[0], -result[1], result[2]["id"]))
    items = [
        {**{key: value for key, value in item.items() if key not in ("skillName", "aliases")}, "similarity": similarity}
        for _, similarity, item in ranked[:RESULT_LIMIT]
    ]
    return CriterionSuggestionResult(status="ok" if items else "no_matches", totalJobs=index.total_jobs, items=items)


def suggest_skills(indexes: list[CriterionSuggestionIndex], description: list[str],
                   embedder: CriterionEmbedder, topic_min_similarity: float) -> SkillSuggestionResult:
    if not any(index.job_items or any(item["category"] == "skills" for item in index.items) for index in indexes):
        return SkillSuggestionResult()

    if any(index.model_version != MODEL_VERSION
           or len(index.vectors) != len(index.items) * DIMENSIONS * 4
           or len(index.job_vectors or b"") != len(index.job_items or []) * DIMENSIONS * 4 for index in indexes):
        LOGGER.warning("Skill suggestion index needs to be rebuilt.")
        raise CriteriaUnavailable(STALE_INDEX)
    description_text = "\n".join(description)
    embedding = query_embedding(description_text, embedder)
    skills = {}
    totals = Counter()
    occurrences = Counter()
    topic_jobs = 0
    normalized_description = skill_key(description_text)
    for index in indexes:
        job_items = index.job_items or []
        job_vectors = index.job_vectors or b""
        scores = index_scores(index.vectors, len(index.items), embedding)
        for item, similarity in zip(index.items, scores, strict=True):
            if item["category"] == "skills":
                name = item.get("skillName") or item["text"]
                if item["text"] == f"Kỹ năng {name}" and ROLE_NAME.fullmatch(name):
                    continue
                if item["id"] not in skills:
                    name = spellings(name)[0]
                    mentioned = bool(skill_pattern(name, item.get("aliases", [])).search(normalized_description))
                    skills[item["id"]] = (item, float(similarity), name, mentioned)
                totals[item["id"]] += item["jobCount"]
        if job_items:
            scores = index_scores(job_vectors, len(job_items), embedding)
            for job, score in zip(job_items, scores, strict=True):
                if score >= topic_min_similarity:
                    topic_jobs += 1
                    occurrences.update(set(job["criterionIds"]))

    def unique_ranked(ids):
        seen = set()
        ranked = []
        for id_ in ids:
            key = skill_key(skills[id_][2])
            if key not in seen:
                seen.add(key)
                ranked.append(id_)
                if len(ranked) == SKILL_LIMIT:
                    break
        return ranked

    semantic = unique_ranked(sorted(skills, key=lambda id_: (not skills[id_][3], -skills[id_][1], id_)))
    popular = unique_ranked(sorted(
        (id_ for id_ in occurrences if id_ in skills),
        key=lambda id_: (not skills[id_][3], -occurrences[id_], -skills[id_][1], id_),
    ))

    def result(id_: str) -> SkillSuggestion:
        item, similarity, name, mentioned = skills[id_]
        criterion = {key: value for key, value in item.items() if key not in ("skillName", "jobCount", "aliases")}
        return SkillSuggestion(
            criterion=RubricRequirement.model_validate(criterion),
            skillName=name,
            similarity=similarity,
            totalJobCount=totals[id_],
            similarJobCount=occurrences[id_],
            mentionedInDescription=mentioned,
        )

    return SkillSuggestionResult(
        semantic=[result(id_) for id_ in semantic],
        popular=[result(id_) for id_ in popular],
        similarJobs=topic_jobs,
    )


def requirement_excerpt(requirements: str, skill_pattern: re.Pattern) -> str | None:
    for part in REQUIREMENT_BREAK.split(requirements):
        excerpt = " ".join(part.split()).strip(" :-–")
        match = skill_pattern.search(excerpt)
        if not match:
            continue
        if len(excerpt) <= EXCERPT_LIMIT:
            return excerpt
        # Keep the matched skill in view when the source has no usable sentence separators.
        window = max(EXCERPT_LIMIT, len(match.group()))
        start = max(0, min(match.start() - min(100, window - len(match.group())), len(excerpt) - window))
        end = start + window
        if start and (boundary := excerpt.find(" ", start, match.start())) != -1:
            start = boundary + 1
        if end < len(excerpt) and (boundary := excerpt.rfind(" ", match.end(), end)) != -1:
            end = boundary
        return ("…" if start else "") + excerpt[start:end].strip() + ("…" if end < len(excerpt) else "")
    return None


def rank_topcv_jobs(indexes: list[CriterionSuggestionIndex], description: list[str],
                    embedder: CriterionEmbedder, min_similarity: float) -> list[dict]:
    def has_content(job):
        data = job.get("topcv") or {}
        return data.get("description") or data.get("requirements")

    topcv_indexes = [index for index in indexes if any(has_content(job) for job in index.job_items or [])]
    if not topcv_indexes:
        return []
    if any(index.model_version != MODEL_VERSION or
           len(index.job_vectors or b"") != len(index.job_items) * DIMENSIONS * 4 for index in topcv_indexes):
        raise CriteriaUnavailable(STALE_INDEX)

    embedding = query_embedding("\n".join(description), embedder)
    ranked = []
    for index in topcv_indexes:
        scores = index_scores(index.job_vectors, len(index.job_items), embedding)
        for job, score in zip(index.job_items, scores, strict=True):
            if score >= min_similarity and has_content(job):
                ranked.append((float(score), job))
    ranked.sort(key=lambda entry: (-entry[0], entry[1]["id"]))
    return [job for _, job in ranked]


def skill_requirement_examples(indexes: list[CriterionSuggestionIndex], body: JobDraftInput, ranked: list[dict]) -> JobRequirementExamples:
    items = [SkillRequirementExample(skillName=criterion.skillName) for criterion in body.criteria]
    if not items or not ranked:
        return JobRequirementExamples(items=items)
    canonical = defaultdict(dict)
    for index in indexes:
        for skill in index.items:
            if skill["category"] == "skills":
                canonical[skill_key(spellings(skill.get("skillName") or skill["text"])[0])][skill["id"]] = skill.get("aliases", [])

    for item in items:
        name = skill_key(spellings(item.skillName)[0])
        linked = canonical.get(name, {})
        aliases = [alias for group in linked.values() for alias in group]
        pattern = skill_pattern(item.skillName, aliases)
        # Stable sort gives linked jobs priority while keeping the similarity order in each group.
        candidates = sorted(ranked, key=lambda job: not linked.keys() & set(job["criterionIds"]))
        for job in candidates:
            topcv = job["topcv"]
            if excerpt := requirement_excerpt(topcv.get("requirements", ""), pattern):
                item.example = JobRequirementExample(jobId=job["id"], jobTitle=topcv["title"], excerpt=excerpt)
                break
    return JobRequirementExamples(items=items)


def find_job_requirement_examples(indexes: list[CriterionSuggestionIndex], body: JobDraftInput,
                                  embedder: CriterionEmbedder, min_similarity: float) -> JobRequirementExamples:
    ranked = rank_topcv_jobs(indexes, body.description, embedder, min_similarity) if body.criteria else []
    return skill_requirement_examples(indexes, body, ranked)


def retrieve_job_draft_context(indexes: list[CriterionSuggestionIndex], body: JobDraftInput,
                               embedder: CriterionEmbedder, min_similarity: float
                               ) -> tuple[list[JobDraftReference], list[SkillRequirementExample]]:
    ranked = rank_topcv_jobs(indexes, body.description, embedder, min_similarity)
    references = [
        JobDraftReference(
            jobId=job["id"],
            jobTitle=job["topcv"]["title"],
            description=job["topcv"].get("description", "")[:DRAFT_SECTION_LIMIT],
            requirements=job["topcv"].get("requirements", "")[:DRAFT_SECTION_LIMIT],
        )
        for job in ranked[:DRAFT_REFERENCE_LIMIT]
    ]
    examples = skill_requirement_examples(indexes, body, ranked).items
    return references, examples


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    load = commands.add_parser("import", help="Nạp và thay thế toàn bộ bộ tiêu chí gợi ý.")
    load.add_argument("file", type=Path)
    jina = commands.add_parser("import-jina-db", help="Nạp chỉ mục Jina v3 đã tạo sẵn từ SQLite 9router.")
    jina.add_argument("file", type=Path)
    jina.add_argument("--topcv-raw", type=Path, help="Ghép mô tả và yêu cầu ứng viên từ JSON TopCV theo mã JD.")
    args = parser.parse_args()
    settings = Settings()

    engine, sessions = make_database(settings.database_url)
    try:
        if args.command == "import-jina-db":
            industries, jobs, skills = import_jina_index(sessions, args.file, args.topcv_raw)
            print(f"Đã nạp {jobs} JD và {skills} kỹ năng Jina v3 cho {industries} ngành.")
            return

        corpus = CriterionCorpus.model_validate_json(args.file.read_text(encoding="utf-8-sig"))
        with httpx.Client(timeout=20, follow_redirects=False) as client:
            total = replace_index(sessions, corpus, CriterionEmbedder(settings.jina_api_key, client))
        print(f"Đã cập nhật tiêu chí cho {total} ngành từ {len(corpus.jobs)} JD.")
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"Nguồn dữ liệu hoặc cấu hình embedding không hợp lệ. {error}\n")
    except httpx.HTTPError as error:
        http_status = error.response.status_code if isinstance(error, httpx.HTTPStatusError) else None
        message = f"HTTP {http_status}" if http_status is not None else type(error).__name__
        parser.exit(1, f"Không thể tạo embedding qua Jina. {message}\n")
    except SQLAlchemyError:
        parser.exit(1, "Không thể lưu bộ tiêu chí. Kiểm tra kết nối cơ sở dữ liệu và migration Alembic.\n")
    finally:
        engine.dispose()


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
