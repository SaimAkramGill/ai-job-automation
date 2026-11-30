import logging
from pathlib import Path
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.email_service import send_action_email
from app.models import AuthToken, Job, Profile, Resume, User, utc_now
from app.schemas import (
    AccountDeleteRequest,
    JobCreate,
    JobRead,
    PasswordResetConfirm,
    PasswordResetRequest,
    ProfileRead,
    ProfileUpdate,
    ResendVerificationRequest,
    TokenRead,
    UserCreate,
    UserRead,
    VerifyEmailRequest,
)
from app.security import (
    create_access_token,
    hash_one_time_token,
    hash_password,
    new_one_time_token,
    verify_password,
)

logger = logging.getLogger("jobpilot")
limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])
app = FastAPI(title=settings.app_name, version="0.2.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


def issue_action_token(
    db: Session, user: User, purpose: str, expires_minutes: int
) -> str:
    db.query(AuthToken).filter(
        AuthToken.user_id == user.id,
        AuthToken.purpose == purpose,
        AuthToken.consumed_at.is_(None),
    ).update({"consumed_at": utc_now()})
    raw_token = new_one_time_token()
    record = AuthToken(
        user_id=user.id,
        purpose=purpose,
        token_hash=hash_one_time_token(raw_token),
        expires_at=utc_now() + timedelta(minutes=expires_minutes),
    )
    db.add(record)
    db.commit()
    return raw_token


def consume_action_token(db: Session, raw_token: str, purpose: str) -> User:
    token_hash = hash_one_time_token(raw_token)
    record = db.scalar(
        select(AuthToken).where(
            AuthToken.token_hash == token_hash,
            AuthToken.purpose == purpose,
            AuthToken.consumed_at.is_(None),
            AuthToken.expires_at > utc_now(),
        )
    )
    if record is None:
        raise HTTPException(status_code=400, detail="Invalid or expired link")
    record.consumed_at = utc_now()
    db.flush()
    user = db.get(User, record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=400, detail="Invalid or expired link")
    return user


def send_account_link(user: User, token: str, purpose: str) -> None:
    if purpose == "verify_email":
        subject = "Verify your JobPilot email"
        path = "/verify-email"
    else:
        subject = "Reset your JobPilot password"
        path = "/reset-password"
    url = f"{settings.public_base_url.rstrip('/')}{path}?token={token}"
    send_action_email(user.email, subject, url)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "jobpilot-api"}


@app.post(f"{settings.api_v1_prefix}/auth/register", response_model=UserRead, status_code=201)
@limiter.limit("5/minute")
def register(request: Request, payload: UserCreate, db: Session = Depends(get_db)) -> UserRead:
    normalized_email = str(payload.email).lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(email=normalized_email, password_hash=hash_password(payload.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    db.refresh(user)
    try:
        token = issue_action_token(
            db, user, "verify_email", settings.verification_token_expire_minutes
        )
        send_account_link(user, token, "verify_email")
    except Exception:
        logger.exception("Could not send verification email")
    return UserRead(id=user.id, email=user.email, is_active=user.is_active, email_verified=False)


@app.post(f"{settings.api_v1_prefix}/auth/verify-email")
@limiter.limit("10/minute")
def verify_email(
    request: Request, payload: VerifyEmailRequest, db: Session = Depends(get_db)
) -> dict[str, str]:
    user = consume_action_token(db, payload.token, "verify_email")
    user.email_verified_at = utc_now()
    db.commit()
    return {"message": "Email verified. You can now sign in."}


@app.post(f"{settings.api_v1_prefix}/auth/resend-verification")
@limiter.limit("3/hour")
def resend_verification(
    request: Request,
    payload: ResendVerificationRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user = db.scalar(select(User).where(User.email == str(payload.email).lower()))
    if user is not None and user.is_active and user.email_verified_at is None:
        try:
            token = issue_action_token(
                db, user, "verify_email", settings.verification_token_expire_minutes
            )
            send_account_link(user, token, "verify_email")
        except Exception:
            logger.exception("Could not resend verification email")
    return {"message": "If the account needs verification, an email will be sent."}


@app.post(f"{settings.api_v1_prefix}/auth/login", response_model=TokenRead)
@limiter.limit("10/minute")
def login(
    request: Request,
    form: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
) -> TokenRead:
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    if user.email_verified_at is None:
        raise HTTPException(status_code=403, detail="Please verify your email before signing in")
    return TokenRead(access_token=create_access_token(user.id, user.token_version))


@app.post(f"{settings.api_v1_prefix}/auth/request-password-reset")
@limiter.limit("3/hour")
def request_password_reset(
    request: Request,
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user = db.scalar(select(User).where(User.email == str(payload.email).lower()))
    if user is not None and user.is_active:
        try:
            token = issue_action_token(
                db, user, "password_reset", settings.password_reset_token_expire_minutes
            )
            send_account_link(user, token, "password_reset")
        except Exception:
            logger.exception("Could not send password reset email")
    return {"message": "If an account exists, password reset instructions will be sent."}


@app.post(f"{settings.api_v1_prefix}/auth/reset-password")
@limiter.limit("5/minute")
def reset_password(
    request: Request,
    payload: PasswordResetConfirm,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    user = consume_action_token(db, payload.token, "password_reset")
    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    db.commit()
    return {"message": "Password updated. Please sign in again."}


@app.get(f"{settings.api_v1_prefix}/users/me", response_model=UserRead)
def read_me(user: User = Depends(get_current_user)) -> UserRead:
    return UserRead(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        email_verified=user.email_verified_at is not None,
    )


@app.get(f"{settings.api_v1_prefix}/users/me/export")
def export_account(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> dict:
    profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
    jobs = list(
        db.scalars(select(Job).where(Job.user_id == user.id).order_by(Job.created_at.asc()))
    )
    return {
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "account": {
            "email": user.email,
            "created_at": user.created_at.isoformat(),
            "email_verified": user.email_verified_at is not None,
        },
        "profile": (
            {
                "full_name": profile.full_name,
                "contact_email": profile.contact_email,
                "phone": profile.phone,
                "headline": profile.headline,
                "location": profile.location,
                "summary": profile.summary,
                "skills": profile.skills,
                "experience": profile.experience,
                "education": profile.education,
                "languages": profile.languages,
                "work_authorization": profile.work_authorization,
            }
            if profile
            else None
        ),
        "resumes": [
            {"id": resume.id, "filename": resume.original_filename, "sha256": resume.sha256,
             "review_status": resume.review_status, "created_at": resume.created_at.isoformat()}
            for resume in db.scalars(select(Resume).where(Resume.user_id == user.id))
        ],
        "jobs": [
            {
                "source": job.source,
                "external_id": job.external_id,
                "title": job.title,
                "company": job.company,
                "location": job.location,
                "description": job.description,
                "url": job.url,
                "match_score": job.match_score,
                "created_at": job.created_at.isoformat(),
            }
            for job in jobs
        ],
    }


@app.delete(f"{settings.api_v1_prefix}/users/me", status_code=204)
def delete_account(
    payload: AccountDeleteRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    if not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=400, detail="Password confirmation failed")
    for resume in db.scalars(select(Resume).where(Resume.user_id == user.id)):
        stored_file = Path(settings.upload_dir) / resume.storage_key
        if stored_file.is_file():
            stored_file.unlink()
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(f"{settings.api_v1_prefix}/profile", response_model=ProfileRead | None)
def read_profile(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> Profile | None:
    return db.scalar(select(Profile).where(Profile.user_id == user.id))


@app.put(f"{settings.api_v1_prefix}/profile", response_model=ProfileRead)
def update_profile(
    payload: ProfileUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Profile:
    profile = db.scalar(select(Profile).where(Profile.user_id == user.id))
    if profile is None:
        profile = Profile(user_id=user.id)
        db.add(profile)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return profile


@app.post(f"{settings.api_v1_prefix}/jobs", response_model=JobRead, status_code=201)
def create_job(
    payload: JobCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Job:
    job = Job(user_id=user.id, **payload.model_dump())
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


@app.get(f"{settings.api_v1_prefix}/jobs", response_model=list[JobRead])
def list_jobs(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[Job]:
    return list(
        db.scalars(select(Job).where(Job.user_id == user.id).order_by(Job.created_at.desc()))
    )


from app.resumes import router as resumes_router

app.include_router(resumes_router)


# M3 job-source API
from pydantic import BaseModel, Field
from app.models import JobSearchPreference
from app.job_sources import router as job_sources_router
app.include_router(job_sources_router)


class SearchPreferenceUpdate(BaseModel):
    locations: list[str] = Field(default=["Austria", "Germany", "Switzerland", "Denmark"], min_length=1, max_length=20)
    workplace_types: list[str] = Field(default=["onsite", "hybrid", "remote"], min_length=1, max_length=3)
    frequency: str = "daily"
    discovery_mode: str = "both"


@app.get(f"{settings.api_v1_prefix}/job-preferences")
def read_job_preferences(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    pref = db.scalar(select(JobSearchPreference).where(JobSearchPreference.user_id == user.id))
    if pref is None:
        return {"locations": ["Austria", "Germany", "Switzerland", "Denmark"], "workplace_types": ["onsite", "hybrid", "remote"], "frequency": "daily", "discovery_mode": "both"}
    return {"locations": pref.locations, "workplace_types": pref.workplace_types, "frequency": pref.frequency, "discovery_mode": pref.discovery_mode}


@app.put(f"{settings.api_v1_prefix}/job-preferences")
def update_job_preferences(payload: SearchPreferenceUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    if payload.frequency != "daily" or payload.discovery_mode != "both":
        raise HTTPException(400, "M3 supports daily scheduled sync and both manual and scheduled discovery")
    if any(x not in {"onsite", "hybrid", "remote"} for x in payload.workplace_types):
        raise HTTPException(400, "Invalid workplace type")
    pref = db.scalar(select(JobSearchPreference).where(JobSearchPreference.user_id == user.id))
    if pref is None:
        pref = JobSearchPreference(user_id=user.id)
        db.add(pref)
    pref.locations, pref.workplace_types = payload.locations, payload.workplace_types
    pref.frequency, pref.discovery_mode = payload.frequency, payload.discovery_mode
    db.commit()
    return {"locations": pref.locations, "workplace_types": pref.workplace_types, "frequency": pref.frequency, "discovery_mode": pref.discovery_mode}
