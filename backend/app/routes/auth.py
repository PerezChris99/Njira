from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    LoginRequest,
    OperatorPrincipal,
    authenticate,
    create_access_token,
    get_current_operator,
    require_operator,
    verify_password,
)
from app.config import get_settings
from app.db import get_db
from app.middleware.rate_limit import limiter
from app.models.operator import Operator
from app.services.audit_service import record_audit
from app.services.mfa_service import (
    consume_recovery_code,
    decrypt_totp_secret,
    encrypt_totp_secret,
    generate_recovery_codes,
    generate_totp_secret,
    provisioning_uri,
    verify_totp,
)
from app.time_utils import as_utc

router = APIRouter(prefix="/api/auth", tags=["auth"])
settings = get_settings()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    email: str
    full_name: str
    mfa_enabled: bool
    mfa_setup_only: bool = False


class MfaChallengeResponse(BaseModel):
    mfa_required: bool = True


class MfaEnrollmentRequiredResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    email: str
    full_name: str
    mfa_enabled: bool = False
    mfa_setup_only: bool = True
    mfa_enrollment_required: bool = True


class MfaEnrollRequest(BaseModel):
    password: str = Field(min_length=1, max_length=200)


class MfaCodeRequest(BaseModel):
    code: str = Field(min_length=6, max_length=32)


class MfaDisableRequest(BaseModel):
    password: str = Field(min_length=1, max_length=200)
    code: str = Field(min_length=6, max_length=32)


@router.post(
    "/token",
    response_model=TokenResponse | MfaChallengeResponse | MfaEnrollmentRequiredResponse,
)
@limiter.limit("5/minute")
async def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    operator = (await db.execute(
        select(Operator)
        .where(Operator.email == payload.email)
        .with_for_update()
    )).scalar_one_or_none()

    if operator is None:
        # The environment-configured administrator is a one-time bootstrap identity.
        # After it is materialized as an Operator, only the database password applies.
        if not authenticate(payload.email, payload.password):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password",
            )
        operator = Operator(
            email=payload.email,
            full_name=payload.email.split("@", 1)[0],
            password_hash=settings.admin_password_hash,
            role="owner",
            is_active=True,
        )
        db.add(operator)
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            operator = (await db.execute(
                select(Operator)
                .where(Operator.email == payload.email)
                .with_for_update()
            )).scalar_one_or_none()
            if (
                operator is None
                or not operator.is_active
                or not verify_password(payload.password, operator.password_hash)
            ):
                raise HTTPException(status_code=401, detail="Invalid email or password") from None
    elif not operator.is_active or not verify_password(payload.password, operator.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    if operator.mfa_enabled:
        if not payload.mfa_code:
            await db.rollback()
            return MfaChallengeResponse()

        if not operator.mfa_secret_encrypted:
            await db.rollback()
            raise HTTPException(status_code=401, detail="MFA is unavailable for this account.")

        secret = decrypt_totp_secret(operator.mfa_secret_encrypted)
        matched_step = verify_totp(
            secret,
            payload.mfa_code,
            last_used_step=operator.mfa_last_used_step,
        )
        if matched_step is not None:
            operator.mfa_last_used_step = matched_step
        else:
            remaining = consume_recovery_code(
                payload.mfa_code,
                operator.mfa_backup_code_hashes or [],
            )
            if remaining is None:
                await db.rollback()
                raise HTTPException(status_code=401, detail="Invalid email, password or MFA code.")
            operator.mfa_backup_code_hashes = remaining

    elif settings.mfa_enforced and operator.role in settings.mfa_required_role_list:
        actor = OperatorPrincipal(
            id=operator.id,
            email=operator.email,
            full_name=operator.full_name,
            role=operator.role,
            mfa_setup_only=True,
        )
        await record_audit(
            db,
            actor,
            action="operator.mfa.enrollment_required",
            entity_type="operator",
            entity_id=operator.id,
            details={"role": operator.role},
            request=request,
        )
        await db.commit()
        return MfaEnrollmentRequiredResponse(
            access_token=create_access_token(
                operator.email,
                operator.role,
                operator.id,
                mfa_setup_only=True,
                token_version=operator.token_version,
            ),
            role=operator.role,
            email=operator.email,
            full_name=operator.full_name,
        )

    operator.last_login_at = datetime.now(timezone.utc)
    actor = OperatorPrincipal(
        id=operator.id,
        email=operator.email,
        full_name=operator.full_name,
        role=operator.role,
    )
    await record_audit(
        db,
        actor,
        action="operator.login",
        entity_type="operator",
        entity_id=operator.id,
        details={"mfa_used": operator.mfa_enabled},
        request=request,
    )
    await db.commit()

    return TokenResponse(
        access_token=create_access_token(
            operator.email,
            operator.role,
            operator.id,
            token_version=operator.token_version,
        ),
        role=operator.role,
        email=operator.email,
        full_name=operator.full_name,
        mfa_enabled=operator.mfa_enabled,
    )


@router.get("/me")
async def current_operator(
    actor: OperatorPrincipal = Depends(get_current_operator),
):
    return {
        "id": actor.id,
        "email": actor.email,
        "full_name": actor.full_name,
        "role": actor.role,
        "mfa_setup_only": actor.mfa_setup_only,
    }


@router.get("/mfa")
async def mfa_status(
    response: Response,
    actor: OperatorPrincipal = Depends(get_current_operator),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    operator = await db.get(Operator, actor.id)
    if operator is None:
        raise HTTPException(status_code=404, detail="Operator not found.")
    pending = (
        operator.mfa_secret_encrypted
        and not operator.mfa_enabled
        and operator.mfa_enrollment_expires_at
        and as_utc(operator.mfa_enrollment_expires_at) > datetime.now(timezone.utc)
    )
    return {
        "enabled": operator.mfa_enabled,
        "required_by_policy": (
            settings.mfa_enforced
            and operator.role in settings.mfa_required_role_list
        ),
        "enrollment_pending": bool(pending),
        "enrollment_required": actor.mfa_setup_only,
        "recovery_codes_remaining": len(operator.mfa_backup_code_hashes or []),
    }


@router.post("/mfa/enroll")
@limiter.limit("3/hour")
async def begin_mfa_enrollment(
    payload: MfaEnrollRequest,
    request: Request,
    response: Response,
    actor: OperatorPrincipal = Depends(get_current_operator),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    await db.rollback()
    async with db.begin():
        operator = (await db.execute(
            select(Operator).where(Operator.id == actor.id).with_for_update()
        )).scalar_one_or_none()
        if operator is None:
            raise HTTPException(status_code=404, detail="Operator not found.")
        if not operator.is_active or not verify_password(payload.password, operator.password_hash):
            raise HTTPException(status_code=401, detail="Current password was not accepted.")
        if operator.mfa_enabled:
            raise HTTPException(
                status_code=409,
                detail="MFA is already enabled. Disable it before enrolling a new authenticator.",
            )

        secret = generate_totp_secret()
        operator.mfa_secret_encrypted = encrypt_totp_secret(secret)
        operator.mfa_enrollment_expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
        operator.mfa_last_used_step = None
        operator.mfa_backup_code_hashes = []
        await record_audit(
            db,
            actor,
            action="operator.mfa.enrollment_started",
            entity_type="operator",
            entity_id=operator.id,
            request=request,
        )

    return {
        "secret": secret,
        "provisioning_uri": provisioning_uri(secret, operator.email),
        "expires_at": operator.mfa_enrollment_expires_at,
        "message": (
            "Add this account to an authenticator app, then confirm with the six-digit "
            "code. The secret is shown only once."
        ),
    }


@router.post("/mfa/confirm")
@limiter.limit("5/minute")
async def confirm_mfa_enrollment(
    payload: MfaCodeRequest,
    request: Request,
    response: Response,
    actor: OperatorPrincipal = Depends(get_current_operator),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    recovery_codes: list[str] = []
    await db.rollback()
    async with db.begin():
        operator = (await db.execute(
            select(Operator).where(Operator.id == actor.id).with_for_update()
        )).scalar_one_or_none()
        if operator is None:
            raise HTTPException(status_code=404, detail="Operator not found.")
        now = datetime.now(timezone.utc)
        if operator.mfa_enabled:
            raise HTTPException(status_code=409, detail="MFA is already enabled.")
        if (
            not operator.mfa_secret_encrypted
            or not operator.mfa_enrollment_expires_at
            or as_utc(operator.mfa_enrollment_expires_at) <= now
        ):
            operator.mfa_secret_encrypted = None
            operator.mfa_enrollment_expires_at = None
            raise HTTPException(
                status_code=409,
                detail="MFA enrollment expired. Start enrollment again.",
            )

        secret = decrypt_totp_secret(operator.mfa_secret_encrypted)
        matched_step = verify_totp(secret, payload.code, last_used_step=operator.mfa_last_used_step)
        if matched_step is None:
            raise HTTPException(status_code=422, detail="The authenticator code was not accepted.")

        recovery_codes, hashes = generate_recovery_codes()
        operator.mfa_enabled = True
        operator.mfa_enabled_at = now
        operator.mfa_enrollment_expires_at = None
        operator.mfa_last_used_step = matched_step
        operator.mfa_backup_code_hashes = hashes
        operator.token_version += 1
        await record_audit(
            db,
            actor,
            action="operator.mfa.enabled",
            entity_type="operator",
            entity_id=operator.id,
            details={"recovery_codes_issued": len(recovery_codes)},
            request=request,
        )

    return {
        "enabled": True,
        "recovery_codes": recovery_codes,
        "warning": "Save these recovery codes now. They are shown only once.",
    }


@router.post("/mfa/disable")
@limiter.limit("5/minute")
async def disable_mfa(
    payload: MfaDisableRequest,
    request: Request,
    response: Response,
    actor: OperatorPrincipal = Depends(get_current_operator),
    db: AsyncSession = Depends(get_db),
):
    response.headers["Cache-Control"] = "no-store"
    await db.rollback()
    async with db.begin():
        operator = (await db.execute(
            select(Operator).where(Operator.id == actor.id).with_for_update()
        )).scalar_one_or_none()
        if operator is None:
            raise HTTPException(status_code=404, detail="Operator not found.")
        if not operator.is_active or not verify_password(payload.password, operator.password_hash):
            raise HTTPException(status_code=401, detail="Current password was not accepted.")
        if not operator.mfa_enabled or not operator.mfa_secret_encrypted:
            raise HTTPException(status_code=409, detail="MFA is not enabled.")
        if settings.mfa_enforced and operator.role in settings.mfa_required_role_list:
            raise HTTPException(
                status_code=409,
                detail=(
                    "MFA is mandatory for this role. Change the deployment MFA policy "
                    "before disabling it."
                ),
            )

        secret = decrypt_totp_secret(operator.mfa_secret_encrypted)
        matched_step = verify_totp(
            secret,
            payload.code,
            last_used_step=operator.mfa_last_used_step,
        )
        if matched_step is None:
            remaining = consume_recovery_code(
                payload.code,
                operator.mfa_backup_code_hashes or [],
            )
            if remaining is None:
                raise HTTPException(
                    status_code=401,
                    detail="The authenticator or recovery code was not accepted.",
                )

        operator.mfa_secret_encrypted = None
        operator.mfa_enabled = False
        operator.mfa_enrollment_expires_at = None
        operator.mfa_last_used_step = None
        operator.mfa_backup_code_hashes = []
        operator.mfa_enabled_at = None
        operator.token_version += 1
        await record_audit(
            db,
            actor,
            action="operator.mfa.disabled",
            entity_type="operator",
            entity_id=operator.id,
            request=request,
        )

    return {"enabled": False, "message": "MFA has been disabled for this account."}
