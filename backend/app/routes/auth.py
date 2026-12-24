from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    LoginRequest,
    OperatorPrincipal,
    authenticate,
    create_access_token,
    require_operator,
    verify_password,
)
from app.config import get_settings
from app.db import get_db
from app.models.operator import Operator
from app.middleware.rate_limit import limiter
from app.services.audit_service import record_audit

router = APIRouter(prefix="/api/auth", tags=["auth"])
settings = get_settings()


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str
    email: str
    full_name: str


@router.post("/token", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(request: Request, payload: LoginRequest, db: AsyncSession = Depends(get_db)):
    operator = (await db.execute(
        select(Operator).where(Operator.email == payload.email)
    )).scalar_one_or_none()

    if operator is None:
        # The environment-configured administrator is a one-time bootstrap identity.
        # After it is materialized as an Operator, only the database password applies.
        if not authenticate(payload.email, payload.password):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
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
                select(Operator).where(Operator.email == payload.email)
            )).scalar_one_or_none()
            if operator is None or not operator.is_active or not verify_password(payload.password, operator.password_hash):
                raise HTTPException(status_code=401, detail="Invalid email or password") from None
    elif not operator.is_active or not verify_password(payload.password, operator.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    operator.last_login_at = datetime.now(timezone.utc)
    actor = OperatorPrincipal(
        id=operator.id,
        email=operator.email,
        full_name=operator.full_name,
        role=operator.role,
    )
    await record_audit(
        db, actor,
        action="operator.login",
        entity_type="operator",
        entity_id=operator.id,
        request=request,
    )
    await db.commit()

    return TokenResponse(
        access_token=create_access_token(
            operator.email, operator.role, operator.id, operator.token_version
        ),
        role=operator.role,
        email=operator.email,
        full_name=operator.full_name,
    )


@router.get("/me")
async def current_operator(actor: OperatorPrincipal = Depends(require_operator)):
    return {
        "id": actor.id,
        "email": actor.email,
        "full_name": actor.full_name,
        "role": actor.role,
    }
