from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import Base, engine, get_db
from app.dependencies import get_current_user
from app.models import Job, Profile, User
from app.schemas import JobCreate, JobRead, ProfileRead, ProfileUpdate, TokenRead, UserCreate, UserRead
from app.security import create_access_token, hash_password, verify_password

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.app_name, version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "jobpilot-api"}


@app.post(f"{settings.api_v1_prefix}/auth/register", response_model=UserRead, status_code=201)
def register(payload: UserCreate, db: Session = Depends(get_db)) -> User:
    normalized_email = str(payload.email).lower()
    existing = db.scalar(select(User).where(User.email == normalized_email))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(email=normalized_email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@app.post(f"{settings.api_v1_prefix}/auth/login", response_model=TokenRead)
def login(
    form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)
) -> TokenRead:
    user = db.scalar(select(User).where(User.email == form.username.lower()))
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")
    return TokenRead(access_token=create_access_token(str(user.id)))


@app.get(f"{settings.api_v1_prefix}/users/me", response_model=UserRead)
def read_me(user: User = Depends(get_current_user)) -> User:
    return user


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
    return list(db.scalars(select(Job).where(Job.user_id == user.id).order_by(Job.created_at.desc())))
