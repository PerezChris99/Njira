from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.models.operator import Operator

settings = get_settings()
bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class OperatorPrincipal:
    id: str
    email: str
    full_name: str
    role: str
    mfa_setup_only: bool = False


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=200)
    mfa_code: str | None = Field(default=None, min_length=6, max_length=32)

    @field_validator("password")
    @classmethod
    def password_byte_limit(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Passwords must not exceed 72 UTF-8 bytes.")
        return value

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Passwords must contain at least 12 characters.")
    password_bytes = password.encode("utf-8")
    if len(password_bytes) > 72:
        raise ValueError("Passwords must not exceed 72 UTF-8 bytes.")
    return bcrypt.hashpw(password_bytes, bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        password_bytes = password.encode("utf-8")
        if len(password_bytes) > 72:
            return False
        return bcrypt.checkpw(password_bytes, password_hash.encode("ascii"))
    except (ValueError, TypeError, UnicodeError):
        return False


def authenticate(email: str, password: str) -> bool:
    """Bootstrap credential check used only before the first owner row exists."""
    if (
        email.strip().lower() != str(settings.admin_email).lower()
        or not settings.admin_password_hash
    ):
        return False
    return verify_password(password, settings.admin_password_hash)


def create_access_token(
    subject: str,
    role: str = "owner",
    operator_id: str | None = None,
    mfa_setup_only: bool = False,
    token_version: int = 1,
) -> str:
    now = datetime.now(timezone.utc)
    lifetime = (
        min(settings.jwt_access_token_minutes, 10)
        if mfa_setup_only
        else settings.jwt_access_token_minutes
    )
    payload = {
        "sub": subject,
        "role": role,
        "oid": operator_id,
        "mfa_setup_only": mfa_setup_only,
        "ver": token_version,
        "iat": now,
        "exp": now + timedelta(minutes=lifetime),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


async def get_current_operator(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> OperatorPrincipal:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )
    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        operator_id = payload.get("oid")
        token_version = payload.get("ver")
        subject = payload.get("sub")
        if (
            not isinstance(operator_id, str)
            or not isinstance(subject, str)
            or not isinstance(token_version, int)
        ):
            raise ValueError("Token is not bound to an operator account")
    except (jwt.InvalidTokenError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from None

    operator = await db.get(Operator, operator_id)
    if operator is None or not operator.is_active or operator.email != subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Operator account is inactive or unavailable",
        )
    token_version = payload.get("ver", 0)
    if not isinstance(token_version, int) or token_version != operator.token_version:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session has been revoked. Sign in again.",
        )
    token_setup_only = payload.get("mfa_setup_only") is True
    policy_setup_only = (
        settings.mfa_enforced
        and operator.role in settings.mfa_required_role_list
        and not operator.mfa_enabled
    )
    return OperatorPrincipal(
        id=operator.id,
        email=operator.email,
        full_name=operator.full_name,
        role=operator.role,
        mfa_setup_only=token_setup_only or policy_setup_only,
    )


async def require_operator(
    actor: OperatorPrincipal = Depends(get_current_operator),
) -> OperatorPrincipal:
    if actor.mfa_setup_only:
        raise HTTPException(
            status_code=403,
            detail="Complete MFA enrollment before using the operator workspace.",
        )
    if actor.role not in {"owner", "dispatcher", "viewer", "auditor"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Operator access required",
        )
    return actor


async def require_dispatcher(
    actor: OperatorPrincipal = Depends(get_current_operator),
) -> OperatorPrincipal:
    if actor.mfa_setup_only:
        raise HTTPException(
            status_code=403,
            detail="Complete MFA enrollment before using the operator workspace.",
        )
    if actor.role not in {"owner", "dispatcher"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Dispatcher permission required",
        )
    return actor


async def require_owner(
    actor: OperatorPrincipal = Depends(get_current_operator),
) -> OperatorPrincipal:
    if actor.mfa_setup_only:
        raise HTTPException(
            status_code=403,
            detail="Complete MFA enrollment before using the operator workspace.",
        )
    if actor.role != "owner":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner permission required",
        )
    return actor


# Backwards-compatible name for write operations while route dependencies are migrated.
require_admin = require_dispatcher
