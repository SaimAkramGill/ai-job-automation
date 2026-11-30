import io
from docx import Document


def make_docx():
    doc = Document()
    for line in [
        "Alex Example", "alex@example.com", "Python, FastAPI, Docker",
        "EXPERIENCE", "Software Engineer at Example Co", "Built APIs with Python",
        "EDUCATION", "MSc Computer Science",
    ]:
        doc.add_paragraph(line)
    output = io.BytesIO()
    doc.save(output)
    return output.getvalue()


def register_and_login(client, email):
    client.post("/api/v1/auth/register", json={"email": email, "password": "Strong-password-123"})
    token = client.sent_messages[-1]["url"].split("token=")[1]
    client.post("/api/v1/auth/verify-email", json={"token": token})
    response = client.post("/api/v1/auth/login", data={"username": email, "password": "Strong-password-123"})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_resume_upload_review_and_tenant_isolation(client, monkeypatch, tmp_path):
    monkeypatch.setattr("app.resumes.settings.upload_dir", str(tmp_path))
    owner = register_and_login(client, "resume-owner@example.com")
    other = register_and_login(client, "resume-other@example.com")
    upload = client.post(
        "/api/v1/resumes",
        headers=owner,
        files={"file": ("profile.docx", make_docx(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert upload.status_code == 201, upload.text
    resume = upload.json()
    assert resume["review_status"] == "needs_review"
    assert resume["extracted_fields"]["email"] == "alex@example.com"
    assert "Python" in resume["extracted_fields"]["skills"]
    assert client.get(f"/api/v1/resumes/{resume['id']}", headers=other).status_code == 404
    reviewed = client.put(
        f"/api/v1/resumes/{resume['id']}/review",
        headers=owner,
        json={"confirm": True, "extracted_fields": {**resume["extracted_fields"], "work_authorization": "Austria"}},
    )
    assert reviewed.status_code == 200
    assert reviewed.json()["review_status"] == "confirmed"
    profile = client.get("/api/v1/profile", headers=owner).json()
    assert profile["full_name"] == "Alex Example"
    assert profile["work_authorization"] == "Austria"
    assert client.get("/api/v1/profile", headers=other).json() is None


def test_rejects_non_document_upload(client):
    owner = register_and_login(client, "upload-check@example.com")
    response = client.post("/api/v1/resumes", headers=owner, files={"file": ("bad.pdf", b"not a pdf", "application/pdf")})
    assert response.status_code == 415
