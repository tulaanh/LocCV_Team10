import json
import sqlite3
from contextlib import closing
from dataclasses import replace

import httpx
import pytest
from fastapi.testclient import TestClient
from google import genai
from sqlalchemy import func, select

from backend.ai import ground_job_requirements
from backend.auth import get_identity
from backend.criteria import import_jina_index
from backend.criterion_embeddings import DIMENSIONS, MODEL_NAME
from backend.main import create_app
from backend.models import Job
from backend.schemas import JobDraft, JobDraftInput
from .conftest import headers
from .fakes import fake_identity
from .test_criteria_suggestions import FakeEmbedder


@pytest.fixture
def topcv_index(app, tmp_path):
    source = tmp_path / "jina.db"
    topcv = tmp_path / "topcv.json"
    jobs = {
        "topcv-top": (0.95, "Chỉ đề cập NoSQL và Scala.", [1, 2, 3]),
        "topcv-alias": (0.85, "Kỹ năng:Viết báo cáo.Nắm vững ReactJS để phát triển giao diện. Dùng ASP.NET cho API.", [2]),
        "topcv-sql": (0.75, "Yêu cầu:- Phân tích dữ liệu- Sử dụng SQL để truy vấn dữ liệu.", [1]),
        "topcv-low": (0.4, "Sử dụng Rust để phát triển phần mềm.", [3]),
        "topcv-unlinked": (0.9, "Dùng SQL để xử lý bảng lương.", []),
        "other-source": (0.99, "Sử dụng Rust để phát triển phần mềm.", [3]),
    }
    embedder = FakeEmbedder({id_: details[0] for id_, details in jobs.items()})
    vectors = dict(zip(jobs, embedder.embed(list(jobs), query=False), strict=True))
    with closing(sqlite3.connect(source)) as db, db:
        db.executescript("""
            CREATE TABLE jobs (job_id TEXT PRIMARY KEY, category TEXT, model_name TEXT, dim INTEGER, embedding BLOB);
            CREATE TABLE canonical_skills (
                id INTEGER PRIMARY KEY, skill_text TEXT, aliases_json TEXT, model_name TEXT, dim INTEGER, embedding BLOB
            );
            CREATE TABLE job_canonical_skills (job_id TEXT, skill_id INTEGER);
        """)
        db.executemany("INSERT INTO jobs VALUES (?, 'INFORMATION-TECHNOLOGY', ?, ?, ?)", [
            (job_id, MODEL_NAME, DIMENSIONS, vector.tobytes()) for job_id, vector in vectors.items()
        ])
        db.executemany("INSERT INTO canonical_skills VALUES (?, ?, ?, ?, ?, ?)", [
            (id_, skill, aliases, MODEL_NAME, DIMENSIONS, vectors["topcv-top"].tobytes())
            for id_, skill, aliases in [(1, "SQL", '[]'), (2, "React", '["ReactJS"]'), (3, "Rust", '[]'), (4, "ASP.NET", '[]')]
        ])
        db.executemany("INSERT INTO job_canonical_skills VALUES (?, ?)", [
            (id_, skill_id) for id_, (_, _, skills) in jobs.items() for skill_id in skills
        ])
    topcv.write_text(json.dumps({"jobs": [
        {"job_id": job_id, "job_title": f"Vị trí {job_id}", "requirements": description,
         "description": f"Nhiệm vụ của {job_id}. " + "Triển khai theo đặc tả. " * 70}
        for job_id, (_, description, _) in reversed(list(jobs.items())) if job_id.startswith("topcv-")
    ]}), encoding="utf-8")
    # ASP.NET has no indexed job link. Literal matches still count as evidence.
    assert import_jina_index(app.state.sessions, source, topcv) == (1, 6, 3)
    return FakeEmbedder({})


@pytest.fixture
def draft_app(app):
    settings = replace(
        app.state.settings,
        gemini_api_key="test-gemini-key",
        gemini_job_draft_model="gemini-3.5-flash-lite",
        ai_timeout=5,
        ai_daily_limit=1,
    )
    application = create_app(settings)
    application.dependency_overrides[get_identity] = fake_identity
    return application


def mock_gemini(monkeypatch, handler):
    client_class = genai.Client

    def make_client(**kwargs):
        options = kwargs["http_options"]
        options.async_client_args = {"transport": httpx.MockTransport(handler)}
        return client_class(**kwargs)

    monkeypatch.setattr(genai, "Client", make_client)


def gemini_response(draft):
    return httpx.Response(200, json={"candidates": [{
        "finishReason": "STOP",
        "content": {"role": "model", "parts": [{"text": json.dumps(draft, ensure_ascii=False)}]},
    }]})


def test_topcv_preview_uses_linked_skills_and_aliases_without_gemini(app, client, topcv_index):
    endpoint = "/api/me/job-requirement-examples"
    app.state.criteria_embedder = topcv_index
    body = {
        "description": ["Phân tích dữ liệu và xây dựng giao diện."],
        "criteria": [
            {"skillName": skill, "text": f"Kỹ năng {skill}", "importance": "preferred"}
            for skill in ("SQL", "React", "Rust", "ASP.NET")
        ],
    }
    assert client.post(endpoint, json=body).status_code == 401
    assert client.post(endpoint, json=body, headers=headers()).status_code == 403
    response = client.post(endpoint, json=body, headers=headers("recruiter"))
    assert response.status_code == 200
    assert response.json()["items"] == [
        {"skillName": "SQL", "example": {
            "jobId": "topcv-sql", "jobTitle": "Vị trí topcv-sql", "excerpt": "Sử dụng SQL để truy vấn dữ liệu.",
        }},
        {"skillName": "React", "example": {
            "jobId": "topcv-alias", "jobTitle": "Vị trí topcv-alias", "excerpt": "Nắm vững ReactJS để phát triển giao diện.",
        }},
        {"skillName": "Rust", "example": None},
        {"skillName": "ASP.NET", "example": {
            "jobId": "topcv-alias", "jobTitle": "Vị trí topcv-alias", "excerpt": "Dùng ASP.NET cho API.",
        }},
    ]
    assert topcv_index.calls == [(True, body["description"])]
    suggestions = client.post("/api/me/skill-suggestions", json={"description": body["description"]},
                              headers=headers("recruiter"))
    assert suggestions.status_code == 200
    assert "aliases" not in suggestions.json()["semantic"][0]["criterion"]


def test_job_draft_calls_gemini_with_selected_criteria_and_never_creates_job(client, draft_app, topcv_index, monkeypatch):
    endpoint = "/api/me/job-drafts"
    body = {
        "description": ["Phát triển giao diện web."],
        "criteria": [
            {"skillName": "React", "text": "Viết kiểm thử thành phần React", "importance": "required"},
            {"skillName": "Rust", "text": "Viết công cụ bằng Rust", "importance": "preferred"},
        ],
    }
    draft = {
        "title": "Lập trình viên Frontend",
        "description": ["Phát triển và bảo trì giao diện web."],
        "requirements": ["Bắt buộc có kỹ năng viết kiểm thử thành phần React.", "Ưu tiên biết viết công cụ bằng Rust."],
    }
    recruiter_headers = headers("recruiter")
    assert client.post(endpoint, json=body, headers=recruiter_headers).status_code == 503

    def handler(request):
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.url.path.endswith("/models/gemini-3.5-flash-lite:generateContent")
        assert request.headers["x-goog-api-key"] == "test-gemini-key"
        payload = json.loads(request.content)
        prompt_data = json.loads(payload["contents"][0]["parts"][0]["text"])
        references = prompt_data.pop("jobReferences")
        assert [ref["title"] for ref in references] == ["Vị trí topcv-top", "Vị trí topcv-unlinked", "Vị trí topcv-alias"]
        assert references[0]["description"].startswith("Nhiệm vụ của topcv-top.")
        assert len(references[0]["description"]) <= 1200
        assert prompt_data == {
            **body, "requirementExamples": [{"skillName": "React", "excerpt": "Nắm vững ReactJS để phát triển giao diện."}],
        }
        config = payload["generationConfig"]
        assert config["responseMimeType"] == "application/json"
        assert set(config["responseSchema"]["properties"]) == {"title", "description", "requirements", "skills"}
        assert "additionalProperties" not in config["responseSchema"] and "additional_properties" not in config["responseSchema"]
        return gemini_response(draft)

    mock_gemini(monkeypatch, handler)
    draft_app.state.criteria_embedder = topcv_index
    with TestClient(draft_app) as enabled:
        assert enabled.post(endpoint, json=body).status_code == 401
        assert enabled.post(endpoint, json=body, headers=headers()).status_code == 403
        response = enabled.post(endpoint, json=body, headers=recruiter_headers)
        assert response.status_code == 200
        assert response.json() == {
            **draft, "skills": [],
            "sources": [{"jobId": id_, "jobTitle": f"Vị trí {id_}"} for id_ in ("topcv-top", "topcv-unlinked", "topcv-alias")],
        }
        assert topcv_index.calls == [(True, body["description"])]
        assert enabled.post(endpoint, json=body, headers=recruiter_headers).status_code == 429
        with draft_app.state.sessions() as db:
            assert db.scalar(select(func.count()).select_from(Job)) == 0


def test_job_draft_restores_selected_requirements_when_model_omits_them(draft_app, monkeypatch):
    description = ["Viết và kiểm thử các thành phần giao diện."]
    criteria = [
        {"skillName": "React", "text": "Xây dựng thành phần React", "importance": "required"},
        {"skillName": "Vitest", "text": "Viết kiểm thử thành phần", "importance": "preferred"},
    ]
    content = {"title": "Lập trình viên Frontend", "description": description, "requirements": ["Giao tiếp tốt"]}
    mock_gemini(monkeypatch, lambda request: gemini_response(content))
    with TestClient(draft_app) as enabled:
        response = enabled.post("/api/me/job-drafts", json={"description": description, "criteria": criteria},
                                headers=headers("recruiter"))
    assert response.status_code == 200
    assert response.json()["requirements"] == [
        "Bắt buộc — Xây dựng thành phần React",
        "Ưu tiên — Vitest. Viết kiểm thử thành phần",
    ]


@pytest.mark.parametrize("with_references", [True, False])
def test_job_draft_can_run_directly_from_description(draft_app, topcv_index, monkeypatch, with_references):
    description = ["Phát triển giao diện React."]
    generated = {
        "title": "Lập trình viên Frontend",
        "description": ["Phát triển và bảo trì các thành phần giao diện bằng React."],
        "requirements": ["Biết xây dựng các thành phần giao diện bằng React."],
        "skills": ["React"],
    }
    requests = []
    def handler(request):
        payload = json.loads(request.content)
        requests.append(json.loads(payload["contents"][0]["parts"][0]["text"]))
        return gemini_response(generated)

    if with_references:
        draft_app.state.criteria_embedder = topcv_index
    mock_gemini(monkeypatch, handler)
    with TestClient(draft_app) as enabled:
        response = enabled.post("/api/me/job-drafts", json={"description": description}, headers=headers("recruiter"))
    assert response.status_code == 200, response.text
    data = response.json()
    sources = data.pop("sources")
    assert data == generated
    assert len(sources) == (3 if with_references else 0)
    assert len(requests) == 1
    assert requests[0]["description"] == description
    assert requests[0]["criteria"] == []
    assert ("jobReferences" in requests[0]) == with_references

def test_job_draft_recovers_requirements_from_explicit_skills_only():
    body = JobDraftInput(description=["Phát triển giao diện React và tích hợp REST API."])
    draft = JobDraft(title="Frontend Developer", description=body.description,
                     requirements=[], skills=["React", "REST API", "Redis"])
    assert ground_job_requirements(draft, body).requirements == [
        "Có khả năng sử dụng React trong công việc.",
        "Có khả năng sử dụng REST API trong công việc.",
    ]


def test_generic_requirement_uses_input_task_and_skills_have_unique_labels():
    body = JobDraftInput(
        description=["Tích hợp REST API và xử lý trạng thái dữ liệu trống."],
        criteria=[{"skillName": "REST API", "text": "Kỹ năng restful apis", "importance": "preferred"}],
    )
    draft = JobDraft(title="Frontend Developer", description=body.description,
                     requirements=["Ưu tiên ứng viên có kỹ năng REST API"],
                     skills=["REST API", "restful apis"])
    result = ground_job_requirements(draft, body)
    assert result.requirements == ["Ưu tiên ứng viên có khả năng tích hợp REST API và xử lý trạng thái dữ liệu trống."]
    assert result.skills == ["REST API"]
