from dataclasses import replace
from contextlib import closing
import json
import math
import sqlite3

import httpx
import numpy as np
import pytest
from pydantic import ValidationError

from backend.criteria import CriterionCorpus, import_jina_index, replace_index, text_key
from backend.criterion_embeddings import DIMENSIONS, EMBEDDING_URL, MODEL_NAME, CriterionEmbedder
from backend.models import CriterionSuggestionIndex
from .conftest import headers

ENDPOINT = "/api/me/criteria-suggestions"
SKILLS_ENDPOINT = "/api/me/skill-suggestions"
IT = "Công nghệ thông tin"
BODY = {"category": IT, "title": "Frontend React", "description": ["Xây dựng giao diện và kiểm thử thành phần."]}


class FakeEmbedder:
    def __init__(self, similarities):
        self.similarities = similarities
        self.calls = []

    def embed(self, texts, *, query):
        self.calls.append((query, texts))
        values = np.zeros((len(texts), DIMENSIONS), dtype=np.float32)
        for row, content in zip(values, texts, strict=True):
            similarity = 1 if query else self.similarities[content]
            row[:2] = (similarity, math.sqrt(1 - similarity**2))
        return values


@pytest.fixture
def indexed(app):
    app.state.settings = replace(app.state.settings, criteria_min_similarity=0.80)
    criteria = [
        {"id": "react", "text": "Phát triển giao diện React"},
        {"id": "typescript", "text": "Dùng TypeScript"},
        {"id": "testing", "text": "Kiểm thử thành phần"},
        {"id": "excel", "text": "Thành thạo Excel"},
        {"id": "seo", "text": "Tối ưu SEO"},
    ]
    jobs = []
    for index in range(10):
        criterion_ids = ["excel"]
        if index < 2:
            criterion_ids.extend(["react", "react"])
        if index < 8:
            criterion_ids.append("typescript")
        if index < 4:
            criterion_ids.append("testing")
        jobs.append({"id": f"it-{index}", "category": IT, "criterionIds": criterion_ids})
    jobs.append({"id": "marketing", "category": "Marketing", "criterionIds": ["seo", "react"]})
    corpus = CriterionCorpus.model_validate({"criteria": criteria, "jobs": jobs})
    embedder = FakeEmbedder(dict(zip(
        (item["text"] for item in criteria), (0.91, 0.86, 0.95, 0.79, 0.99), strict=True,
    )))
    app.state.criteria_embedder = embedder
    assert replace_index(app.state.sessions, corpus, embedder) == 2
    return embedder


def test_criteria_rank_combines_similarity_and_industry_frequency(client, indexed):
    body = {**BODY, "category": " CÔNG  NGHỆ THÔNG TIN ", "skills": ["React"], "experience": "2 năm"}
    response = client.post(ENDPOINT, json=body, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["status"] == "ok"
    assert data["totalJobs"] == 10
    assert [(item["id"], item["jobCount"]) for item in data["items"]] == [
        ("testing", 4), ("typescript", 8), ("react", 2),
    ]
    assert data["items"][0]["similarity"] == pytest.approx(0.95)
    assert all(item["importance"] == "preferred" for item in data["items"])
    assert "Kiểm thử thành phần" in data["items"][0]["full"]
    assert sum(not query for query, _ in indexed.calls) == 1
    assert indexed.calls[-1] == (True, ["Frontend React\nXây dựng giao diện và kiểm thử thành phần.\nReact\n2 năm"])


def test_criteria_excludes_existing_and_reports_no_matches(client, indexed):
    existing = [" phát triển  GIAO DIỆN react ", "Dùng TypeScript", "Kiểm thử thành phần"]
    response = client.post(ENDPOINT, json={**BODY, "existingTexts": existing}, headers=headers("recruiter"))
    assert response.json() == {"status": "no_matches", "items": [], "totalJobs": 10}


def test_criteria_similarity_floor_can_be_calibrated(app, client, indexed):
    app.state.settings = replace(app.state.settings, criteria_min_similarity=0.89)
    response = client.post(ENDPOINT, json=BODY, headers=headers("recruiter"))
    assert [item["id"] for item in response.json()["items"]] == ["testing", "react"]


def test_criteria_permission_validation_and_empty_corpus(client):
    assert client.post(ENDPOINT, json=BODY).status_code == 401
    assert client.post(ENDPOINT, json=BODY, headers=headers()).status_code == 403
    for description in ([], ["   "], ["x" * 2001]):
        response = client.post(ENDPOINT, json={**BODY, "description": description}, headers=headers("recruiter"))
        assert response.status_code == 422
    response = client.post(ENDPOINT, json=BODY, headers=headers("recruiter"))
    assert response.json() == {"status": "no_data", "items": [], "totalJobs": 0}


def test_criteria_model_failure_has_recoverable_response(client, indexed, monkeypatch):
    def unavailable(*args, **kwargs):
        raise RuntimeError("embedding engine unavailable")

    monkeypatch.setattr(indexed, "embed", unavailable)
    response = client.post(ENDPOINT, json=BODY, headers=headers("recruiter"))
    assert response.status_code == 503
    assert response.json() == {"detail": "Tạm thời chưa thể gợi ý tiêu chí. Vui lòng thử lại."}


def test_criteria_limit_ties_and_replacing_existing_index(app, client, indexed):
    criteria = [{"id": f"criterion-{index}", "text": f"Yêu cầu {index}"} for index in reversed(range(9))]
    corpus = CriterionCorpus.model_validate({
        "criteria": criteria,
        "jobs": [{"id": "new-it", "category": IT, "criterionIds": [item["id"] for item in criteria]}],
    })
    failing = FakeEmbedder({})
    with pytest.raises(KeyError):
        replace_index(app.state.sessions, corpus, failing)
    previous = client.post(ENDPOINT, json=BODY, headers=headers("recruiter"))
    assert previous.json()["totalJobs"] == 10
    embedder = FakeEmbedder({item["text"]: 0.9 for item in criteria})
    replace_index(app.state.sessions, corpus, embedder)
    response = client.post(ENDPOINT, json=BODY, headers=headers("recruiter"))
    assert response.json()["totalJobs"] == 1
    assert [item["id"] for item in response.json()["items"]] == [f"criterion-{index}" for index in range(8)]
    response = client.post(ENDPOINT, json={**BODY, "category": "Marketing"}, headers=headers("recruiter"))
    assert response.json()["status"] == "no_data"


def test_corpus_validation_rejects_unknown_and_duplicate_ids():
    criterion = {"id": "react", "text": "Phát triển giao diện React"}
    job = {"id": "it", "category": IT, "criterionIds": ["unknown"]}
    with pytest.raises(ValidationError, match="chưa khai báo"):
        CriterionCorpus.model_validate({"criteria": [criterion], "jobs": [job]})
    job["criterionIds"] = ["react"]
    with pytest.raises(ValidationError, match="Mã tin"):
        CriterionCorpus.model_validate({"criteria": [criterion], "jobs": [job, job]})
    with pytest.raises(ValidationError, match="trùng nội dung"):
        CriterionCorpus.model_validate({"criteria": [criterion, {**criterion, "id": "other"}], "jobs": [job]})


def test_skill_lists_rank_independently_across_all_jobs_over_the_topic_threshold(app, client):
    catalog = [
        ("react", "React", 0.97),
        ("uncommon", "PowerShell", 0.96),
        ("css", "CSS", 0.92),
        ("tests", "Vitest", 0.89),
        ("general", "Giao tiếp", 0.99),
    ]
    criteria = [
        {"id": id_, "text": f"Có kinh nghiệm với {name}", "skillName": name,
         "category": "general" if id_ == "general" else "skills"}
        for id_, name, _ in catalog
    ]
    similarities = {row["text"]: entry[2] for row, entry in zip(criteria, catalog, strict=True)}
    jobs = []
    for index in range(25):
        description = f"Mô tả công việc mẫu {index}"
        similarities[description] = 0.98 - index * 0.015 if index < 23 else 0.20
        ids = ["general"]
        if index < 16:
            ids.append("css")
        if index < 13:
            ids.append("tests")
        if index < 2:
            ids.extend(["react", "react"])
        if index >= 20:
            ids.append("uncommon")
        jobs.append({
            "id": str(index), "category": IT if index % 2 else "Marketing",
            "criterionIds": ids, "description": [description],
        })
    jobs.append({"id": "legacy", "category": IT, "criterionIds": ["react"]})
    corpus = CriterionCorpus.model_validate({"criteria": criteria, "jobs": jobs})
    embedder = FakeEmbedder(similarities)
    app.state.criteria_embedder = embedder
    app.state.settings = replace(app.state.settings, criteria_topic_min_similarity=0.55)
    replace_index(app.state.sessions, corpus, embedder)

    response = client.post(SKILLS_ENDPOINT, json={"description": ["Tìm kỹ năng"]}, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["similarJobs"] == 23
    assert [item["skillName"] for item in data["semantic"]] == ["React", "PowerShell", "CSS", "Vitest"]
    assert [(row["skillName"], row["similarJobCount"]) for row in data["popular"]] == [
        ("CSS", 16), ("Vitest", 13), ("PowerShell", 3), ("React", 2),
    ]
    assert data["semantic"][0]["totalJobCount"] == 3
    assert data["semantic"][1]["totalJobCount"] == 5
    assert data["semantic"][1]["similarJobCount"] == 3
    assert [texts for query, texts in embedder.calls if query] == [["Tìm kỹ năng"]]

    app.state.settings = replace(app.state.settings, criteria_topic_min_similarity=0.99)
    strict = client.post(SKILLS_ENDPOINT, json={"description": ["Tìm kỹ năng"]}, headers=headers("recruiter")).json()
    assert strict["similarJobs"] == 0
    assert strict["popular"] == []
    assert [item["skillName"] for item in strict["semantic"]] == ["React", "PowerShell", "CSS", "Vitest"]


def test_explicit_skills_rank_first_in_both_lists_and_legacy_role_labels_are_hidden(app, client):
    criteria = [
        {"id": "role", "text": "Kỹ năng frontend developer", "skillName": "frontend developer"},
        {"id": "redis", "text": "Kỹ năng Redis", "skillName": "Redis"},
        {"id": "react", "text": "Kỹ năng react", "skillName": "react"},
        {"id": "api", "text": "Kỹ năng restful apis", "skillName": "restful apis"},
    ]
    jobs = [{"id": str(i), "category": IT, "description": [f"JD {i}"],
             "criterionIds": ["role", "redis"] + (["react", "api"] if i == 0 else [])} for i in range(3)]
    corpus = CriterionCorpus.model_validate({"criteria": criteria, "jobs": jobs})
    similarities = {row["text"]: score for row, score in zip(criteria, [0.99, 0.95, 0.75, 0.65], strict=True)}
    similarities.update({f"JD {i}": 0.9 for i in range(3)})
    embedder = FakeEmbedder(similarities)
    app.state.criteria_embedder = embedder
    replace_index(app.state.sessions, corpus, embedder)

    response = client.post(SKILLS_ENDPOINT, json={"description": ["Phát triển giao diện ReactJS và tích hợp REST API."]},
                           headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    for key in ("semantic", "popular"):
        assert [row["skillName"] for row in response.json()[key]] == ["React", "REST API", "Redis"]
        assert [row["mentionedInDescription"] for row in response.json()[key]] == [True, True, False]



def test_skills_keep_semantic_list_for_old_corpora(client, indexed):
    response = client.post(SKILLS_ENDPOINT, json={"description": BODY["description"]}, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    assert response.json()["popular"] == []
    assert response.json()["similarJobs"] == 0
    first = response.json()["semantic"][0]
    assert first["skillName"] == first["criterion"]["text"] == "Kiểm thử thành phần"
    assert first["mentionedInDescription"] is True


def test_skill_api_requires_recruiter_and_description(client):
    body = {"description": BODY["description"]}
    assert client.post(SKILLS_ENDPOINT, json=body).status_code == 401
    assert client.post(SKILLS_ENDPOINT, json=body, headers=headers()).status_code == 403
    assert client.post(SKILLS_ENDPOINT, json={"description": [" "]}, headers=headers("recruiter")).status_code == 422
    assert client.post(SKILLS_ENDPOINT, json=body, headers=headers("recruiter")).json() == {
        "semantic": [], "popular": [], "similarJobs": 0,
    }


def test_jina_default_vectors_are_normalized_and_restored_to_input_order():
    def respond(request):
        assert str(request.url) == EMBEDDING_URL
        assert request.headers["Authorization"] == "Bearer test-key"
        assert json.loads(request.content) == {"model": MODEL_NAME, "input": ["Alpha Beta", "Gamma"]}
        return httpx.Response(200, json={"model": MODEL_NAME, "data": [
            {"index": 1, "embedding": [0, 7, *([0] * (DIMENSIONS - 2))]},
            {"index": 0, "embedding": [3, 0, *([0] * (DIMENSIONS - 2))]},
        ]})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = CriterionEmbedder("test-key", client).embed([" Alpha\nBeta ", "Gamma"], query=True)
    assert result.shape == (2, DIMENSIONS)
    assert result[:, :2].tolist() == [[1, 0], [0, 1]]


def test_import_jina_db_reuses_canonical_vectors_and_validates_model(app, client, tmp_path):
    source = tmp_path / "jobs_jina.db"
    criteria = [("React", 0.9), ("Excel", 0.6)]
    embedder = FakeEmbedder(dict(criteria))
    vectors = embedder.embed([name for name, _ in criteria], query=False)
    app.state.criteria_embedder = FakeEmbedder({})
    with closing(sqlite3.connect(source)) as db, db:
        db.executescript("""
            CREATE TABLE jobs (job_id TEXT PRIMARY KEY, category TEXT, model_name TEXT, dim INTEGER, embedding BLOB);
            CREATE TABLE canonical_skills (id INTEGER PRIMARY KEY, skill_text TEXT, model_name TEXT, dim INTEGER, embedding BLOB);
            CREATE TABLE job_canonical_skills (job_id TEXT, skill_id INTEGER);
        """)
        db.executemany("INSERT INTO jobs VALUES (?, ?, ?, ?, ?)", [
            ("frontend", "INFORMATION-TECHNOLOGY", MODEL_NAME, DIMENSIONS, vectors[0].tobytes()),
            ("other", "SALES", MODEL_NAME, DIMENSIONS, vectors[1].tobytes()),
        ])
        db.executemany("INSERT INTO canonical_skills VALUES (?, ?, ?, ?, ?)", [
            (id_, name, MODEL_NAME, DIMENSIONS, vector.tobytes())
            for id_, ((name, _), vector) in enumerate(zip(criteria, vectors, strict=True), start=1)
        ])
        db.executemany("INSERT INTO job_canonical_skills VALUES (?, ?)", [("frontend", 1), ("frontend", 1), ("other", 2)])

    before = source.read_bytes()
    assert import_jina_index(app.state.sessions, source) == (2, 2, 2)
    assert source.read_bytes() == before
    assert not app.state.criteria_embedder.calls
    response = client.post(SKILLS_ENDPOINT, json={"description": ["Tìm kỹ năng"]}, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["similarJobs"] == 2
    assert [(item["skillName"], item["similarJobCount"]) for item in data["popular"]] == [("React", 1), ("Excel", 1)]
    edited = client.post(ENDPOINT, json=BODY, headers=headers("recruiter"))
    assert edited.json()["items"][0]["text"] == "Kỹ năng React"

    with closing(sqlite3.connect(source)) as db, db:
        db.execute("UPDATE jobs SET model_name = 'different' WHERE job_id = 'frontend'")
    with pytest.raises(ValueError, match="1024 chiều"):
        import_jina_index(app.state.sessions, source)
    with app.state.sessions.begin() as db:
        index = db.get(CriterionSuggestionIndex, text_key(IT))
        assert index.items[0]["skillName"] == "React"
        index.model_version = "old-embedding-model"
    app.state.criteria_embedder.calls.clear()
    rejected = client.post(SKILLS_ENDPOINT, json={"description": ["Tìm kỹ năng"]}, headers=headers("recruiter"))
    assert rejected.status_code == 503
    assert "nạp lại" in rejected.json()["detail"]
    assert not app.state.criteria_embedder.calls
