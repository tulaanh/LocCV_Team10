from .conftest import headers
from .test_workflows import apply, process


def test_verification_permissions_review_and_insights(client, app, job, cv):
    apply(client, job, cv)
    assert process(app)
    task = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    endpoint = f"/api/analyses/{task['id']}"
    for role in ("candidate", "other-recruiter"):
        assert client.get(endpoint + "/verification", headers=headers(role)).status_code == 403
        assert client.put(endpoint + "/review", headers=headers(role), json={
            "verdict": "agree", "humanRecommendation": "interview", "note": "Reviewed the original CV."}).status_code == 403
    proof = client.get(endpoint + "/verification", headers=headers("recruiter")).json()
    assert proof["snapshot"]["criteria"]
    assert proof["cvText"] and proof["review"] is None
    review = {"verdict": "disagree", "humanRecommendation": "clarify", "note": "The project evidence is insufficient."}
    assert client.put(endpoint + "/review", headers=headers("recruiter"), json=review).status_code == 200
    report = client.get(f"/api/jobs/{job['id']}/insights", headers=headers("recruiter")).json()
    assert report["total"] == report["completed"] == report["reviewed"] == report["disagreements"] == 1
    assert report["agreementRate"] == 0.0
    assert report["recommendations"]["interview"] == 1
    assert report["statuses"]["received"] == 1
    assert client.get(f"/api/jobs/{job['id']}/insights", headers=headers("other-recruiter")).status_code == 403
    # Updating the human review cannot modify the AI result or count a second review.
    review.update(humanRecommendation="interview", verdict="agree")
    assert client.put(endpoint + "/review", headers=headers("recruiter"), json=review).status_code == 200
    result = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    assert result["recommendation"] == task["recommendation"] == "interview"
    report = client.get(f"/api/jobs/{job['id']}/insights", headers=headers("recruiter")).json()
    assert report["agreementRate"] == 100.0 and report["disagreements"] == 0
    assert report["reviewed"] == 1


def test_review_rejects_unfinished_invalid_and_missing(client, job, cv):
    application = apply(client, job, cv)
    endpoint = f"/api/analyses/{application['analysis']['id']}/review"
    body = {"verdict": "agree", "humanRecommendation": "interview", "note": "Checked against all criteria."}
    assert client.put(endpoint, headers=headers("recruiter"), json=body).status_code == 409
    for change in ({"humanRecommendation": "invalid"}, {"humanRecommendation": True}, {"note": " "}, {"verdict": "passed"}):
        assert client.put(endpoint, headers=headers("recruiter"), json={**body, **change}).status_code == 422
    assert client.get("/api/analyses/missing/verification", headers=headers("recruiter")).status_code == 404


def test_insights_include_manual_and_exclude_old_revisions(client, app, job, cv, job_body):
    apply(client, job, cv, ai=False)
    report = client.get(f"/api/jobs/{job['id']}/insights", headers=headers("recruiter")).json()
    assert report["manualOnly"] == 1 and report["completed"] == 0 and report["agreementRate"] is None
    assert client.post(f"/api/jobs/{job['id']}/cv-imports/text", headers=headers("recruiter"), json={
        "name": "Review fixture", "text": "React developer with TypeScript experience and frontend projects.", "authorized": True}).status_code == 201
    assert process(app)
    assert client.get(f"/api/jobs/{job['id']}/insights", headers=headers("recruiter")).json()["completed"] == 1
    client.put(f"/api/jobs/{job['id']}", headers=headers("recruiter"), json={**job_body, "requirements": ["New requirements"]})
    report = client.get(f"/api/jobs/{job['id']}/insights", headers=headers("recruiter")).json()
    assert report["total"] == 2 and report["completed"] == 0


def test_uncertain_review_can_remain_unclassified_without_biasing_agreement(client, app, job, cv):
    apply(client, job, cv)
    assert process(app)
    task = client.get(f"/api/jobs/{job['id']}/analyses", headers=headers("recruiter")).json()["items"][0]
    endpoint = f"/api/analyses/{task['id']}/review"
    body = {"verdict": "uncertain", "humanRecommendation": None, "note": "Need to verify the original employment dates."}
    response = client.put(endpoint, headers=headers("recruiter"), json=body)
    assert response.status_code == 200 and response.json()["humanRecommendation"] is None
    report = client.get(f"/api/jobs/{job['id']}/insights", headers=headers("recruiter")).json()
    assert report["reviewed"] == 1 and report["uncertain"] == 1 and report["agreementRate"] is None
    for verdict in ("agree", "disagree"):
        assert client.put(endpoint, headers=headers("recruiter"), json={**body, "verdict": verdict}).status_code == 422
    assert client.put(endpoint, headers=headers("recruiter"), json={**body, "verdict": "agree", "humanRecommendation": "interview"}).status_code == 200
    report = client.get(f"/api/jobs/{job['id']}/insights", headers=headers("recruiter")).json()
    assert report["agreed"] == 1 and report["agreementRate"] == 100.0
