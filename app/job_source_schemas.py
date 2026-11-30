from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl, ConfigDict


class SourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    connector_type: str = Field(min_length=1, max_length=40)
    base_url: HttpUrl | None = None
    config: dict = Field(default_factory=dict)
    enabled: bool = True


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    connector_type: str
    base_url: str | None
    enabled: bool
    health_status: str
    last_synced_at: datetime | None
    last_error: str | None


class PostingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    source_id: int | None
    external_id: str
    title: str
    company: str
    location: str
    workplace_type: str
    employment_type: str
    description: str
    apply_url: str
    published_at: datetime | None
    is_active: bool
    created_at: datetime


class ImportResult(BaseModel):
    imported: int
    updated: int
    skipped: int
