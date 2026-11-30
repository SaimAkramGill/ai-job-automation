from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    is_active: bool
    email_verified: bool


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"


class VerifyEmailRequest(BaseModel):
    token: str = Field(min_length=32, max_length=256)


class ResendVerificationRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    new_password: str = Field(min_length=12, max_length=128)


class AccountDeleteRequest(BaseModel):
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    contact_email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=80)
    headline: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=200)
    summary: str | None = None
    skills: list[str] | None = None
    experience: list[dict] | None = None
    education: list[dict] | None = None
    languages: list[dict] | None = None
    work_authorization: str | None = Field(default=None, max_length=300)


class ProfileRead(ProfileUpdate):
    model_config = ConfigDict(from_attributes=True)
    id: int


class ResumeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    version_of_id: int | None
    original_filename: str
    title: str
    content_type: str
    file_size: int
    sha256: str
    extracted_fields: dict
    review_status: str
    is_primary: bool
    created_at: datetime


class ResumeReview(BaseModel):
    extracted_fields: dict
    confirm: bool = False


class JobCreate(BaseModel):
    source: str = Field(default="manual", max_length=80)
    external_id: str = Field(default="", max_length=300)
    title: str = Field(min_length=1, max_length=300)
    company: str = Field(default="", max_length=300)
    location: str = Field(default="", max_length=300)
    description: str = ""
    url: str = ""
    match_score: float | None = Field(default=None, ge=0, le=100)


class JobRead(JobCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
