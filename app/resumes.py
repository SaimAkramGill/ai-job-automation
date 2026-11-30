import hashlib
import io
import re
import uuid
from pathlib import Path

from docx import Document
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import Profile, Resume, User
from app.schemas import ResumeRead, ResumeReview

router = APIRouter(prefix="/api/v1/resumes", tags=["resumes"])
ALLOWED = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", b"PK"),
}
SKILL_TERMS = [
    "Python", "Java", "JavaScript", "TypeScript", "SQL", "PostgreSQL", "FastAPI",
    "Django", "Flask", "React", "Next.js", "Docker", "Kubernetes", "AWS", "Azure",
    "GCP", "Machine Learning", "Deep Learning", "NLP", "LLM", "RAG", "LangChain",
    "Hugging Face", "PyTorch", "TensorFlow", "Pandas", "Scikit-learn", "MLflow",
    "Selenium", "Playwright", "Git", "CI/CD", "Agile", "Data Science",
]


def extract_document(data: bytes, suffix: str) -> str:
    try:
        if suffix == ".pdf":
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted:
                raise HTTPException(status_code=422, detail="Password-protected PDFs are not supported.")
            return "\n".join(page.extract_text() or "" for page in reader.pages)[:1_000_000]
        document = Document(io.BytesIO(data))
        return "\n".join(p.text for p in document.paragraphs if p.text.strip())[:1_000_000]
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=422, detail="The document could not be parsed.") from exc


def draft_fields(text: str) -> dict:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    email = next((m.group(0) for line in lines if (m := re.search(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", line, re.I))), "")
    phone = next((m.group(0) for line in lines if (m := re.search(r"\+?[\d][\d ()-]{7,}\d", line))), "")
    skills_lower = text.casefold()
    skills = [term for term in SKILL_TERMS if term.casefold() in skills_lower]
    # Extraction is deliberately conservative: section text is presented for user review,
    # never silently promoted into verified profile facts.
    sections = {}
    current = "other"
    for line in lines:
        heading = line.rstrip(":").casefold()
        if any(word in heading for word in ("experience", "employment", "work history")):
            current = "experience"
            sections.setdefault(current, [])
        elif any(word in heading for word in ("education", "academic")):
            current = "education"
            sections.setdefault(current, [])
        elif any(word in heading for word in ("skills", "technical skills", "competencies")):
            current = "skills"
            sections.setdefault(current, [])
        elif len(line) < 70 and line.isupper():
            current = "other"
        if current in ("experience", "education") and line.casefold() not in ("experience", "education"):
            sections.setdefault(current, []).append(line)
    name = next((line for line in lines[:5] if "@" not in line and len(line.split()) in (2, 3, 4) and not re.search(r"\d", line)), "")
    return {
        "full_name": name,
        "email": email,
        "phone": phone,
        "skills": skills,
        "experience_text": sections.get("experience", []),
        "education_text": sections.get("education", []),
        "location": "",
        "languages": [],
        "work_authorization": "",
        "summary": "",
    }


def owned_resume(db: Session, user_id: int, resume_id: int) -> Resume:
    resume = db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == user_id))
    if resume is None:
        raise HTTPException(status_code=404, detail="Resume not found")
    return resume


@router.post("", response_model=ResumeRead, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    file: UploadFile = File(...),
    version_of_id: int | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    filename = Path(file.filename or "resume").name[:255]
    suffix = Path(filename).suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=415, detail="Only PDF and DOCX resumes are supported.")
    data = await file.read(settings.max_resume_upload_bytes + 1)
    if not data or len(data) > settings.max_resume_upload_bytes:
        raise HTTPException(status_code=413, detail="Resume must be between 1 byte and 10 MB.")
    mime, signature = ALLOWED[suffix]
    if not data.startswith(signature):
        raise HTTPException(status_code=415, detail="File content does not match the selected document type.")
    if version_of_id is not None:
        parent = owned_resume(db, user.id, version_of_id)
    else:
        parent = None
    extracted_text = extract_document(data, suffix)
    if not extracted_text.strip():
        raise HTTPException(status_code=422, detail="No selectable text found. OCR/scanned documents are not supported yet.")
    storage_key = f"{user.id}/{uuid.uuid4().hex}{suffix}"
    path = Path(settings.upload_dir) / storage_key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    resume = Resume(
        user_id=user.id,
        version_of_id=parent.id if parent else None,
        original_filename=filename,
        title=Path(filename).stem[:255],
        storage_key=storage_key,
        content_type=mime,
        file_size=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
        extracted_text=extracted_text,
        extracted_fields=draft_fields(extracted_text),
        review_status="needs_review",
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return resume


@router.get("", response_model=list[ResumeRead])
def list_resumes(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return list(db.scalars(select(Resume).where(Resume.user_id == user.id).order_by(Resume.created_at.desc())))


@router.get("/{resume_id}", response_model=ResumeRead)
def get_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return owned_resume(db, user.id, resume_id)


@router.get("/{resume_id}/file")
def download_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = owned_resume(db, user.id, resume_id)
    path = Path(settings.upload_dir) / resume.storage_key
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Stored resume file not found")
    return FileResponse(path, media_type=resume.content_type, filename=resume.original_filename)


@router.put("/{resume_id}/review", response_model=ResumeRead)
def review_resume(
    resume_id: int,
    payload: ResumeReview,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    resume = owned_resume(db, user.id, resume_id)
    resume.extracted_fields = payload.extracted_fields
    resume.review_status = "confirmed" if payload.confirm else "needs_review"
    if payload.confirm:
        fields = payload.extracted_fields
        profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
        if profile is None:
            profile = Profile(user_id=user.id)
            db.add(profile)
        # Only user-confirmed values are copied into the canonical profile.
        for key in ("full_name", "contact_email", "phone", "location", "summary", "work_authorization"):
            value = fields.get(key)
            if key == "contact_email":
                value = value or fields.get("email")
            if value:
                setattr(profile, key, value)
        if isinstance(fields.get("skills"), list):
            profile.skills = fields["skills"]
        if isinstance(fields.get("experience"), list):
            profile.experience = fields["experience"]
        elif isinstance(fields.get("experience_text"), list):
            profile.experience = [{"description": item} for item in fields["experience_text"]]
        if isinstance(fields.get("education"), list):
            profile.education = fields["education"]
        elif isinstance(fields.get("education_text"), list):
            profile.education = [{"description": item} for item in fields["education_text"]]
        if isinstance(fields.get("languages"), list):
            profile.languages = [item if isinstance(item, dict) else {"name": item} for item in fields["languages"]]
    db.commit()
    db.refresh(resume)
    return resume


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    resume = owned_resume(db, user.id, resume_id)
    path = Path(settings.upload_dir) / resume.storage_key
    if path.is_file():
        path.unlink()
    db.delete(resume)
    db.commit()
    return None
