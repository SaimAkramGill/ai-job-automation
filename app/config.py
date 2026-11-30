from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "JobPilot"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://jobpilot:jobpilot@db:5432/jobpilot"
    secret_key: str
    access_token_expire_minutes: int = 60
    verification_token_expire_minutes: int = 60
    password_reset_token_expire_minutes: int = 30
    cors_origins: str = "http://localhost:3000"
    public_base_url: str = "http://localhost:3000"
    upload_dir: str = "/data/uploads"
    max_resume_upload_bytes: int = 10 * 1024 * 1024
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_from_email: str = "no-reply@jobpilot.local"
    smtp_use_tls: bool = True

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
