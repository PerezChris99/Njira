from functools import lru_cache
from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    app_env: str = "development"
    app_name: str = "Njira API"
    debug: bool = False
    public_base_url: str = ""
    cors_origins: str = "http://localhost:5173"
    log_level: str = "INFO"
    database_url: str = "postgresql+asyncpg://njira:njira@localhost:5432/njira"
    redis_url: str = "redis://localhost:6379/0"
    redis_session_ttl_seconds: int = 3600
    database_pool_size: int = 20
    database_max_overflow: int = 40
    jwt_secret_key: str = "development-only-change-this-secret-before-deploy"
    jwt_algorithm: str = "HS256"
    jwt_access_token_minutes: int = 30
    admin_email: str = "admin@example.com"
    admin_password_hash: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""
    twilio_validate_signature: bool = True
    twilio_messaging_service_sid: str = ""
    twilio_status_callback_url: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    gemini_extraction_timeout_seconds: float = 0.8
    rate_limit_per_minute: int = 60

    @field_validator("app_env")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in {"development", "test", "staging", "production"}:
            raise ValueError("APP_ENV must be development, test, staging, or production")
        return normalized

    @model_validator(mode="after")
    def enforce_production_secrets(self):
        if self.app_env in {"staging", "production"}:
            if len(self.jwt_secret_key) < 32 or self.jwt_secret_key.startswith("development-only"):
                raise ValueError("Set a unique JWT_SECRET_KEY of at least 32 characters")
            if not self.admin_password_hash:
                raise ValueError("ADMIN_PASSWORD_HASH is required outside development")
            if not self.public_base_url.startswith("https://"):
                raise ValueError("PUBLIC_BASE_URL must be HTTPS outside development")
        return self

    @property
    def is_development(self) -> bool:
        return self.app_env in {"development", "test"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

@lru_cache
def get_settings() -> Settings:
    return Settings()
