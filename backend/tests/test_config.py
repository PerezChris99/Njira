import pytest
from pydantic import ValidationError

from app.config import Settings


def production_values():
    return {
        "app_env": "production",
        "public_base_url": "https://api.njira.io",
        "cors_origins": "https://dashboard.njira.io",
        "database_url": "postgresql+asyncpg://njira:R4nd0m-DB-S3cret-Q8vzX1!m@postgres:5432/njira",
        "redis_url": "rediss://redis.example.com:6379/0",
        "jwt_secret_key": "production-secret-" + ("x" * 48),
        "admin_email": "ops@njira.io",
        "admin_password_hash": "$2b$12$" + ("a" * 53),
        "twilio_account_sid": "AC" + ("a" * 32),
        "twilio_auth_token": "t" * 32,
        "twilio_phone_number": "+256700000001",
        "twilio_validate_signature": True,
    }


def test_valid_production_configuration_passes_startup_validation():
    settings = Settings(_env_file=None, **production_values())

    assert settings.app_env == "production"
    assert settings.twilio_validate_signature is True
    assert settings.cors_origin_list == ["https://dashboard.njira.io"]


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"admin_email": "admin@example.com"}, "ADMIN_EMAIL"),
        ({"twilio_auth_token": ""}, "Twilio Account SID and Auth Token"),
        ({"twilio_validate_signature": False}, "signature validation"),
        ({"cors_origins": "http://localhost:5173"}, "HTTPS dashboard origins"),
        ({"database_url": "postgresql+asyncpg://njira:replace-me@postgres:5432/njira"}, "strong, non-placeholder database password"),
        ({"public_base_url": "http://api.njira.io"}, "PUBLIC_BASE_URL must be HTTPS"),
        ({"public_base_url": "https://your-public-domain.example"}, "public HTTPS origin"),

        ({"admin_password_hash": ""}, "ADMIN_PASSWORD_HASH"),
    ],
)
def test_unsafe_production_configuration_is_rejected(override, message):
    values = production_values()
    values.update(override)

    with pytest.raises(ValidationError, match=message):
        Settings(_env_file=None, **values)


def test_development_configuration_keeps_local_defaults():
    settings = Settings(_env_file=None, app_env="development")

    assert settings.is_development is True
    assert settings.database_pool_size == 10
    assert settings.database_max_overflow == 10
