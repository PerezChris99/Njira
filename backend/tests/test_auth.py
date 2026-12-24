import jwt
import pytest
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

from app.auth import (
    create_access_token,
    get_current_operator,
    hash_password,
    verify_password,
)
from app.config import get_settings
from app.models.operator import Operator


def test_jwt_token_has_expiry_and_expected_subject():
    token = create_access_token(get_settings().admin_email)
    payload = jwt.decode(
        token,
        get_settings().jwt_secret_key,
        algorithms=[get_settings().jwt_algorithm],
    )
    assert payload["sub"] == get_settings().admin_email
    assert "exp" in payload


def test_operator_password_hash_is_salted_and_verifiable():
    first = hash_password("correct horse battery staple")
    second = hash_password("correct horse battery staple")

    assert first != second
    assert verify_password("correct horse battery staple", first)
    assert not verify_password("wrong password", first)


def test_operator_passwords_enforce_twelve_character_minimum_and_bcrypt_byte_maximum():
    with pytest.raises(ValueError):
        hash_password("short")
    with pytest.raises(ValueError):
        hash_password("a" * 73)
    assert not verify_password("a" * 73, hash_password("valid password 123"))


@pytest.mark.asyncio
async def test_operator_token_requires_active_database_account(db_session):
    password_hash = hash_password("correct horse battery staple")
    operator = Operator(
        email="active@example.org",
        full_name="Active Operator",
        password_hash=password_hash,
        role="dispatcher",
        is_active=True,
    )
    db_session.add(operator)
    await db_session.commit()

    token = create_access_token(operator.email, operator.role, operator.id)
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
    principal = await get_current_operator(credentials, db_session)

    assert principal.id == operator.id
    assert principal.role == "dispatcher"

    operator.token_version += 1
    await db_session.commit()
    with pytest.raises(HTTPException) as revoked:
        await get_current_operator(credentials, db_session)
    assert revoked.value.status_code == 401

    refreshed_token = create_access_token(
        operator.email, operator.role, operator.id, operator.token_version
    )
    refreshed_credentials = HTTPAuthorizationCredentials(
        scheme="Bearer", credentials=refreshed_token
    )
    refreshed_principal = await get_current_operator(refreshed_credentials, db_session)
    assert refreshed_principal.id == operator.id

    operator.is_active = False
    await db_session.commit()
    with pytest.raises(HTTPException) as disabled:
        await get_current_operator(refreshed_credentials, db_session)
    assert disabled.value.status_code == 401


@pytest.mark.asyncio
async def test_legacy_admin_only_token_is_rejected(db_session):
    token = create_access_token("admin@example.com")
    credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    with pytest.raises(HTTPException) as error:
        await get_current_operator(credentials, db_session)
    assert error.value.status_code == 401
