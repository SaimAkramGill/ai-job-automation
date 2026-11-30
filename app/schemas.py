from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: EmailStr
    is_active: bool


class TokenRead(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, max_length=200)
    headline: str | None = Field(default=None, max_length=300)
    location: str | None = Field(default=None, max_length=200)
    summary: str | None = None


class ProfileRead(ProfileUpdate):
    id: int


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
