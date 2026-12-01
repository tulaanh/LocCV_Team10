from dataclasses import replace
import json
import math
import os
import subprocess
import sys

import numpy as np
import pytest
from pydantic import ValidationError

from backend.criteria import CriterionCorpus, replace_index
from backend.criterion_embeddings import DIMENSIONS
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


def test_skill_lists_rank_independently_across_the_twenty_closest_jobs(app, client):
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
    for index in range(22):
        description = f"Mô tả công việc mẫu {index}"
        similarities[description] = 0.98 - index * 0.02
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
    replace_index(app.state.sessions, corpus, embedder)

    response = client.post(SKILLS_ENDPOINT, json={"description": ["Tìm kỹ năng"]}, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["similarJobs"] == 20
    assert [item["skillName"] for item in data["semantic"]] == ["React", "PowerShell", "CSS", "Vitest"]
    assert [(row["skillName"], row["similarJobCount"]) for row in data["popular"]] == [
        ("CSS", 16), ("Vitest", 13), ("React", 2),
    ]
    assert data["semantic"][0]["totalJobCount"] == 3
    assert data["semantic"][1]["totalJobCount"] == 2
    assert data["semantic"][1]["similarJobCount"] == 0
    assert [texts for query, texts in embedder.calls if query] == [["Tìm kỹ năng"]]


def test_skills_keep_semantic_list_for_old_corpora(client, indexed):
    response = client.post(SKILLS_ENDPOINT, json={"description": BODY["description"]}, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    assert response.json()["popular"] == []
    assert response.json()["similarJobs"] == 0
    first = response.json()["semantic"][0]
    assert first["skillName"] == first["criterion"]["text"] == "Tối ưu SEO"


def test_skill_api_requires_recruiter_and_description(client):
    body = {"description": BODY["description"]}
    assert client.post(SKILLS_ENDPOINT, json=body).status_code == 401
    assert client.post(SKILLS_ENDPOINT, json=body, headers=headers()).status_code == 403
    assert client.post(SKILLS_ENDPOINT, json={"description": [" "]}, headers=headers("recruiter")).status_code == 422
    assert client.post(SKILLS_ENDPOINT, json=body, headers=headers("recruiter")).json() == {
        "semantic": [], "popular": [], "similarJobs": 0,
    }


@pytest.mark.skipif(os.getenv("RUN_CRITERION_ONNX_TEST") != "1", reason="Requires the downloaded ONNX model")
def test_onnx_criteria_import_and_search(app, client, tmp_path):
    corpus = {
        "criteria": [
            {"id": "react", "text": "Phát triển giao diện web bằng React và TypeScript", "skillName": "React"},
            {"id": "tests", "text": "Viết kiểm thử tự động cho các thành phần giao diện"},
            {"id": "seo", "text": "Tối ưu SEO và phân tích chiến dịch marketing"},
        ],
        "jobs": [
            {"id": "frontend-1", "category": IT, "criterionIds": ["react", "tests"],
             "description": ["Phát triển React và viết kiểm thử tự động."]},
            {"id": "frontend-2", "category": IT, "criterionIds": ["react"],
             "description": ["Xây dựng giao diện web bằng React và TypeScript."]},
            {"id": "marketing-1", "category": "Marketing", "criterionIds": ["seo"],
             "description": ["Lập kế hoạch SEO cho trang thương mại điện tử."]},
        ],
    }
    file = tmp_path / "criteria.json"
    file.write_text(json.dumps(corpus, ensure_ascii=False), encoding="utf-8-sig")
    subprocess.run(
        [sys.executable, "-m", "backend.criteria", "import", str(file)],
        env={**os.environ, "DATABASE_URL": app.state.settings.database_url},
        check=True,
        timeout=45,
    )
    body = {**BODY, "description": ["Xây dựng giao diện React và TypeScript, viết kiểm thử cho các thành phần giao diện."]}
    response = client.post(ENDPOINT, json=body, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["status"] == "ok"
    assert data["totalJobs"] == 2
    assert [(item["id"], item["jobCount"]) for item in data["items"]] == [("react", 2), ("tests", 1)]
    skills = client.post(SKILLS_ENDPOINT, json={"description": body["description"]}, headers=headers("recruiter"))
    assert skills.status_code == 200, skills.text
    assert skills.json()["similarJobs"] == 3
    assert skills.json()["popular"][0]["skillName"] == "React"
    assert skills.json()["popular"][0]["similarJobCount"] == 2
