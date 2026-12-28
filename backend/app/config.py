import re
from functools import lru_cache
from ipaddress import ip_address
from typing import Literal
from urllib.parse import unquote, urlsplit

from cryptography.fernet import Fernet
from pydantic import EmailStr, Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    app_name: str = "Njira API"
    debug: bool = False
    public_base_url: str = ""
    public_host: str = ""
    cors_origins: str = "http://localhost:5173"
    trusted_proxy_ips: str = ""
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://njira:njira@localhost:5432/njira"
    redis_url: str = "redis://localhost:6379/0"
    redis_session_ttl_seconds: int = Field(default=3600, ge=60, le=86400)
    call_retention_days: int = Field(default=0, ge=0, le=3650)
    sms_retention_days: int = Field(default=0, ge=0, le=3650)
    reservation_hold_minutes: int = Field(default=20, ge=1, le=1440)
    reservation_maintenance_interval_seconds: int = Field(default=60, ge=10, le=3600)
    database_pool_size: int = Field(default=10, ge=1, le=100)
    database_max_overflow: int = Field(default=10, ge=0, le=100)

    jwt_secret_key: str = "development-only-change-this-secret-before-deploy"
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_access_token_minutes: int = Field(default=30, ge=5, le=1440)
    admin_email: EmailStr = "admin@example.com"
    admin_password_hash: str = ""
    mfa_encryption_key: str = ""
    mfa_required_roles: str = "owner"

    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""
    twilio_validate_signature: bool = True
    twilio_messaging_service_sid: str = ""
    twilio_status_callback_url: str = ""

    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.8-flash"
    gemini_extraction_timeout_seconds: float = Field(default=0.8, gt=0, le=10)
    rate_limit_per_minute: int = Field(default=60, ge=1, le=10000)

    @field_validator("app_env")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        normalized = value.lower().strip()
        if normalized not in {"development", "test", "staging", "production"}:
            raise ValueError("APP_ENV must be development, test, staging, or production")
        return normalized

    @field_validator("trusted_proxy_ips")
    @classmethod
    def validate_trusted_proxy_ips(cls, value: str) -> str:
        addresses = []
        for candidate in value.split(","):
            candidate = candidate.strip()
            if not candidate:
                continue
            try:
                addresses.append(str(ip_address(candidate)))
            except ValueError as exc:
                raise ValueError(
                    "TRUSTED_PROXY_IPS must contain only explicit IP addresses"
                ) from exc
        return ",".join(addresses)

    @field_validator("admin_email")
    @classmethod
    def normalize_admin_email(cls, value: str) -> str:
        normalized = str(value).strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("ADMIN_EMAIL must be a valid email address")
        return normalized

    @field_validator("twilio_phone_number")
    @classmethod
    def validate_twilio_phone(cls, value: str) -> str:
        normalized = value.strip()
        if normalized and not re.fullmatch(r"\+[1-9]\d{7,14}", normalized):
            raise ValueError("TWILIO_PHONE_NUMBER must be an E.164 number")
        return normalized

    @field_validator("twilio_account_sid")
    @classmethod
    def validate_account_sid(cls, value: str) -> str:
        normalized = value.strip()
        if normalized and not re.fullmatch(r"AC[a-fA-F0-9]{32}", normalized):
            raise ValueError("TWILIO_ACCOUNT_SID must be a Twilio Account SID")
        return normalized

    @field_validator("twilio_messaging_service_sid")
    @classmethod
    def validate_messaging_service_sid(cls, value: str) -> str:
        normalized = value.strip()
        if normalized and not re.fullmatch(r"MG[a-fA-F0-9]{32}", normalized):
            raise ValueError("TWILIO_MESSAGING_SERVICE_SID must be a Twilio Messaging Service SID")
        return normalized

    @model_validator(mode="after")
    def enforce_production_secrets(self):
        if self.app_env in {"staging", "production"}:
            if self.debug:
                raise ValueError("DEBUG must be false outside development")
            if (
                len(self.jwt_secret_key) < 32
                or len(set(self.jwt_secret_key)) < 16
                or self.jwt_secret_key.startswith("development-only")
                or any(
                    marker in self.jwt_secret_key.lower()
                    for marker in ("replace", "change-me", "placeholder", "your-secret", "example")
                )
            ):
                raise ValueError("Set a unique JWT_SECRET_KEY of at least 32 characters")
            if not re.fullmatch(r"\$2[aby]\$\d{2}\$[./A-Za-z0-9]{53}", self.admin_password_hash):
                raise ValueError("ADMIN_PASSWORD_HASH must be a valid bcrypt hash")
            try:
                Fernet(self.mfa_encryption_key.encode("ascii"))
            except (ValueError, UnicodeError):
                raise ValueError(
                    "MFA_ENCRYPTION_KEY must be a valid Fernet key outside development"
                ) from None
            if "owner" not in self.mfa_required_role_list:
                raise ValueError("MFA_REQUIRED_ROLES must include owner outside development")
            admin_domain = str(self.admin_email).rsplit("@", 1)[-1].lower()
            if (
                admin_domain in {"example.com", "example.org", "example.net"}
                or admin_domain.endswith((".example", ".test", ".invalid"))
            ):
                raise ValueError("Replace the placeholder ADMIN_EMAIL before deployment")
            if not self.public_base_url.startswith("https://"):
                raise ValueError("PUBLIC_BASE_URL must be HTTPS outside development")
            public_url = urlsplit(self.public_base_url)
            public_host = self.public_host.strip().lower().rstrip(".")
            if (
                public_url.scheme != "https"
                or not public_url.hostname
                or public_url.hostname.endswith((".example", ".test", ".invalid"))
                or public_url.hostname.startswith("your-")
                or public_url.username
                or public_url.password
                or public_url.path not in {"", "/"}
                or public_url.query
                or public_url.fragment
                or not re.fullmatch(
                    r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\\.)+[a-z]{2,63}",
                    public_host,
                )
                or public_host != public_url.hostname.lower()
            ):
                raise ValueError(
                    "PUBLIC_BASE_URL must be the public HTTPS origin and PUBLIC_HOST must be its matching bare hostname"
                )
            if not self.database_url.startswith("postgresql+asyncpg://"):
                raise ValueError("Set a PostgreSQL asyncpg DATABASE_URL")
            database_url = urlsplit(self.database_url)
            database_password = unquote(database_url.password or "")
            if (
                not database_url.hostname
                or not database_password
                or len(database_password) < 24
                or any(
                    marker in database_password.lower()
                    for marker in ("replace", "change-me", "password", "example")
                )
            ):
                raise ValueError(
                    "DATABASE_URL must contain a strong, non-placeholder database password"
                )
            redis_url = urlsplit(self.redis_url)
            redis_host = (redis_url.hostname or "").lower()
            redis_password = unquote(redis_url.password or "")
            if (
                redis_url.scheme != "rediss"
                or not redis_host
                or redis_host.endswith((".example", ".example.com", ".test", ".invalid"))
                or redis_host.startswith(("your-", "replace-", "placeholder"))
                or not redis_url.username
                or len(redis_password) < 24
                or any(
                    marker in redis_password.lower()
                    for marker in ("replace", "change-me", "placeholder", "your_password", "upstash_password")
                )
            ):
                raise ValueError(
                    "REDIS_URL must use a real redis TLS URL with a strong non-placeholder password"
                )
            if (
                not self.twilio_account_sid
                or len(self.twilio_auth_token) < 32
                or len(set(self.twilio_auth_token)) < 16
            ):
                raise ValueError(
                    "A valid Twilio Account SID and Auth Token are required outside development"
                )
            if not self.twilio_phone_number and not self.twilio_messaging_service_sid:
                raise ValueError("Configure a Twilio number or Messaging Service SID")
            if not self.twilio_validate_signature:
                raise ValueError(
                    "Twilio signature validation must remain enabled outside development"
                )
            if self.twilio_status_callback_url:
                callback_url = urlsplit(self.twilio_status_callback_url)
                if (
                    callback_url.scheme != "https"
                    or not callback_url.hostname
                    or callback_url.hostname.endswith(
                        (".example", ".example.com", ".test", ".invalid")
                    )
                    or callback_url.username
                    or callback_url.password
                ):
                    raise ValueError("TWILIO_STATUS_CALLBACK_URL must be an absolute HTTPS URL")
            origins = self.cors_origin_list
            if not origins or "*" in origins:
                raise ValueError("CORS_ORIGINS must list explicit dashboard origins")
            for origin in origins:
                parsed = urlsplit(origin)
                if (
                    parsed.scheme != "https"
                    or not parsed.hostname
                    or parsed.hostname in {"localhost", "127.0.0.1"}
                    or parsed.hostname.endswith((".example", ".example.com", ".test", ".invalid"))
                    or parsed.username
                    or parsed.password
                    or parsed.path not in {"", "/"}
                    or parsed.query
                    or parsed.fragment
                ):
                    raise ValueError(
                        "Production CORS origins must be explicit HTTPS dashboard origins"
                    )
        return self

    @property
    def mfa_required_role_list(self) -> set[str]:
        allowed = {"owner", "dispatcher", "viewer", "auditor"}
        return {
            role.strip().lower()
            for role in self.mfa_required_roles.split(",")
            if role.strip().lower() in allowed
        }

    @property
    def mfa_enforced(self) -> bool:
        return self.app_env in {"staging", "production"}

    @property
    def trusted_proxy_ip_list(self) -> set[str]:
        return {item for item in self.trusted_proxy_ips.split(",") if item}

    @property
    def is_development(self) -> bool:
        return self.app_env in {"development", "test"}

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origin.strip().rstrip("/")
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
