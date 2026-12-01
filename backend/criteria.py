"""Build and search the precomputed job-criteria index."""
import argparse
from collections import Counter, defaultdict
import logging
from pathlib import Path
import sys
from unicodedata import normalize

import httpx
from pydantic import Field, model_validator
from sqlalchemy import delete, text
from sqlalchemy.exc import SQLAlchemyError

from .config import Settings
from .criterion_embeddings import DIMENSIONS, MODEL_VERSION, CriterionEmbedder, download_model
from .database import make_database
from .models import CriterionSuggestionIndex
from .rubric import requirement_rules
from .schemas import (
    CriterionId, CriterionImportance, CriterionSuggestionInput, CriterionSuggestionResult,
    Input, JDLine, RubricRequirement, SkillSuggestion, SkillSuggestionResult,
)

RESULT_LIMIT = 8
SKILL_LIMIT = 10
SIMILAR_JOB_LIMIT = 20
LOGGER = logging.getLogger(__name__)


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
    with sessions.begin() as db:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("LOCK TABLE criterion_suggestion_indexes IN SHARE ROW EXCLUSIVE MODE"))
        db.execute(delete(CriterionSuggestionIndex))
        db.add_all(rows)
    return len(rows)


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
        raise CriteriaUnavailable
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
        {**{key: value for key, value in item.items() if key != "skillName"}, "similarity": similarity}
        for _, similarity, item in ranked[:RESULT_LIMIT]
    ]
    return CriterionSuggestionResult(status="ok" if items else "no_matches", totalJobs=index.total_jobs, items=items)


def suggest_skills(indexes: list[CriterionSuggestionIndex], description: list[str],
                   embedder: CriterionEmbedder) -> SkillSuggestionResult:
    if not any(index.job_items or any(item["category"] == "skills" for item in index.items) for index in indexes):
        return SkillSuggestionResult()

    embedding = query_embedding("\n".join(description), embedder)
    skills = {}
    totals = Counter()
    jobs = []
    for index in indexes:
        job_items = index.job_items or []
        job_vectors = index.job_vectors or b""
        if (index.model_version != MODEL_VERSION
                or len(index.vectors) != len(index.items) * DIMENSIONS * 4
                or len(job_vectors) != len(job_items) * DIMENSIONS * 4):
            LOGGER.warning("Skill suggestion index needs to be rebuilt.")
            raise CriteriaUnavailable
        scores = index_scores(index.vectors, len(index.items), embedding)
        for item, similarity in zip(index.items, scores, strict=True):
            if item["category"] == "skills":
                skills.setdefault(item["id"], (item, float(similarity)))
                totals[item["id"]] += item["jobCount"]
        if job_items:
            scores = index_scores(job_vectors, len(job_items), embedding)
            jobs.extend((float(score), job["id"], job["criterionIds"]) for job, score in zip(job_items, scores, strict=True))

    closest = sorted(jobs, key=lambda job: (-job[0], job[1]))[:SIMILAR_JOB_LIMIT]
    occurrences = Counter(criterion_id for _, _, ids in closest for criterion_id in set(ids) if criterion_id in skills)
    semantic = sorted(skills, key=lambda id_: (-skills[id_][1], id_))[:SKILL_LIMIT]
    popular = sorted(occurrences, key=lambda id_: (-occurrences[id_], -skills[id_][1], id_))[:SKILL_LIMIT]

    def result(id_: str) -> SkillSuggestion:
        item, similarity = skills[id_]
        criterion = {key: value for key, value in item.items() if key not in ("skillName", "jobCount")}
        return SkillSuggestion(
            criterion=RubricRequirement.model_validate(criterion),
            skillName=item.get("skillName") or item["text"],
            similarity=similarity,
            totalJobCount=totals[id_],
            similarJobCount=occurrences[id_],
        )

    return SkillSuggestionResult(
        semantic=[result(id_) for id_ in semantic],
        popular=[result(id_) for id_ in popular],
        similarJobs=len(closest),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("download-model", help="Tải tệp mô hình ONNX đã ghim phiên bản.")
    load = commands.add_parser("import", help="Nạp và thay thế toàn bộ bộ tiêu chí gợi ý.")
    load.add_argument("file", type=Path)
    args = parser.parse_args()
    settings = Settings()

    if args.command == "download-model":
        try:
            download_model(settings.criteria_model_dir)
        except (OSError, ValueError, httpx.HTTPError) as error:
            parser.exit(1, f"Tải mô hình thất bại. {error}\n")
        print(f"Đã chuẩn bị mô hình trong {settings.criteria_model_dir}")
        return

    try:
        corpus = CriterionCorpus.model_validate_json(args.file.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        parser.exit(1, f"Nguồn dữ liệu không hợp lệ. {error}\n")
    engine, sessions = make_database(settings.database_url)
    try:
        total = replace_index(sessions, corpus, CriterionEmbedder(settings.criteria_model_dir))
    except SQLAlchemyError:
        parser.exit(1, "Không thể lưu bộ tiêu chí. Kiểm tra kết nối cơ sở dữ liệu và migration Alembic.\n")
    except Exception as error:
        parser.exit(1, f"Không thể tạo embedding ({type(error).__name__}). Kiểm tra tệp mô hình và thư viện ONNX.\n")
    finally:
        engine.dispose()
    print(f"Đã cập nhật tiêu chí cho {total} ngành từ {len(corpus.jobs)} JD.")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    main()
