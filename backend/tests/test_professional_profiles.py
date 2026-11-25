import pytest
from .conftest import headers


def test_company_details_persist_and_appear_on_jobs(client, job):
    body = {"name": "Professional Company", "info": "About our team", "location": "Hà Nội", "industry": "Phần mềm",
            "size": "11–50", "website": "https://company.example", "address": "Office address",
            "contactEmail": "jobs@company.example", "contactPhone": "0123456789"}
    result = client.put("/api/me/company", headers=headers("recruiter"), json=body)
    assert result.status_code == 200
    for key, value in body.items(): assert result.json()[key] == value
    assert client.get("/api/me/company", headers=headers("recruiter")).json()["website"] == body["website"]
    public = client.get(f"/api/jobs/{job['id']}").json()["companyProfile"]
    assert public["contactEmail"] == body["contactEmail"] and public["size"] == "11–50"
    assert "owner_id" not in public and "ownerId" not in public
    assert client.get("/api/me/company", headers=headers("other-recruiter")).json() is None
    assert client.put("/api/me/company", headers=headers(), json=body).status_code == 403
    # Older clients saving the original fields do not silently erase extra details.
    assert client.put("/api/me/company", headers=headers("recruiter"), json={"name": "Renamed", "info": "", "location": ""}).json()["website"] == body["website"]


@pytest.mark.parametrize("change", [{"website": "javascript:alert(1)"}, {"website": "https://user:secret@example.com"}, {"website": "example.com"}, {"contactEmail": "invalid"}, {"size": "Unknown scale"}])
def test_company_invalid_details_rejected(client, change):
    assert client.put("/api/me/company", headers=headers("recruiter"), json={"name": "Company", **change}).status_code == 422


@pytest.mark.parametrize("role", ["candidate", "recruiter"])
def test_role_profile_fields_persist_without_changing_role(client, role):
    body = {"name": "Profile owner", "phone": "0123456789", "headline": "Frontend Developer" if role == "candidate" else "Talent Acquisition",
            "location": "Hà Nội", "bio": "Professional profile summary."}
    result = client.patch("/api/me", headers=headers(role), json=body)
    assert result.status_code == 200 and result.json()["role"] == role
    profile = client.get("/api/me", headers=headers(role)).json()
    assert all(profile[key] == value for key, value in body.items())
    updated = client.patch("/api/me", headers=headers(role), json={"name": "New name"}).json()
    assert updated["headline"] == body["headline"] and updated["phone"] == body["phone"]
    assert client.patch("/api/me", headers=headers(role), json={**body, "role": "admin"}).status_code == 422
