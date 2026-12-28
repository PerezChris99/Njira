import pytest
from pydantic import ValidationError

from app.config import Settings


def production_values():
    return {
        "app_env": "production",
        "public_base_url": "https://api.njira.io",
        "public_host": "api.njira.io",
        "cors_origins": "https://dashboard.njira.io",
        "database_url": "postgresql+asyncpg://njira:R4nd0m-DB-S3cret-Q8vzX1!m@postgres:5432/njira",
        "redis_url": "rediss://default:Upstash-Test-Key-9Q4zB7m2V8w3P6x1@redis.internal:6379/0",
        "jwt_secret_key": "pY8!Jb2#Nq4$Vz6&Lm9@Tg3^Hs5*Rw7%",
        "admin_email": "ops@njira.io",
        "admin_password_hash": "$2b$12$" + ("a" * 53),
        "mfa_encryption_key": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        "twilio_account_sid": "AC" + ("a" * 32),
        "twilio_auth_token": "tW1l10-Auth-2A8!Q9#LmP4zX7?R5cDw8",
        "twilio_phone_number": "+256700000001",
        "twilio_validate_signature": True,
    }


def test_valid_production_configuration_passes_startup_validation():
    settings = Settings(_env_file=None, **production_values())

    assert settings.app_env == "production"
    assert settings.twilio_validate_signature is True
    assert settings.cors_origin_list == ["https://dashboard.njira.io"]
    assert settings.mfa_enforced is True
    assert settings.mfa_required_role_list == {"owner"}


@pytest.mark.parametrize(
    ("override", "message"),
    [
        ({"admin_email": "admin@example.com"}, "ADMIN_EMAIL"),
        ({"twilio_auth_token": ""}, "valid Twilio Account SID and Auth Token"),
        ({"twilio_auth_token": "t" * 40}, "valid Twilio Account SID and Auth Token"),
        ({"jwt_secret_key": "x" * 64}, "unique JWT_SECRET_KEY"),
        (
            {"jwt_secret_key": "REPLACE_WITH_A_UNIQUE_RANDOM_SECRET_AT_LEAST_32_CHARS"},
            "unique JWT_SECRET_KEY",
        ),
        ({"twilio_validate_signature": False}, "signature validation"),
        ({"cors_origins": "http://localhost:5173"}, "HTTPS dashboard origins"),
        (
            {"database_url": "postgresql+asyncpg://njira:replace-me@postgres:5432/njira"},
            "strong, non-placeholder database password",
        ),
        ({"public_base_url": "http://api.njira.io"}, "PUBLIC_BASE_URL must be HTTPS"),
        ({"public_base_url": "https://your-public-domain.example"}, "public HTTPS origin"),
        ({"public_host": "other.njira.io"}, "matching bare hostname"),
        ({"cors_origins": "https://dashboard.example.com"}, "HTTPS dashboard origins"),
        ({"redis_url": "rediss://redis.example.com:6379/0"}, "real redis"),
        (
            {"redis_url": "redis://default:Upstash-Test-Key-9Q4zB7m2V8w3P6x1@redis.internal:6379/0"},
            "real redis",
        ),
        (
            {"redis_url": "rediss://default:UPSTASH_PASSWORD@redis.internal:6379/0"},
            "real redis",
        ),

        ({"admin_password_hash": ""}, "ADMIN_PASSWORD_HASH"),
        ({"mfa_encryption_key": ""}, "MFA_ENCRYPTION_KEY"),
        ({"mfa_encryption_key": "invalid"}, "MFA_ENCRYPTION_KEY"),
        ({"mfa_required_roles": "dispatcher"}, "MFA_REQUIRED_ROLES"),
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
