from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import (
    OperatorPrincipal,
    hash_password,
    require_operator,
    require_owner,
)
from app.db import get_db
from app.models.audit_event import AuditEvent
from app.models.consent_event import ConsentEvent
from app.models.operator import Operator
from app.schemas.operator import OperatorCreate, OperatorRead, OperatorUpdate
from app.services.audit_service import record_audit

router = APIRouter()
operator_router = APIRouter(prefix="/api/operators", tags=["operators"])
audit_router = APIRouter(prefix="/api/audit", tags=["audit"])
consent_router = APIRouter(prefix="/api/consent-events", tags=["consent"])


class AuditEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    actor_email: str
    action: str
    entity_type: str
    entity_id: str | None
    request_id: str | None
    remote_ip: str | None
    details: dict
    occurred_at: datetime


class ConsentEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    phone: str
    purpose: str
    action: str
    channel: str
    wording_version: str
    wording: str
    source_ref: str | None
    metadata_json: dict
    occurred_at: datetime


class AuditPage(BaseModel):
    items: list[AuditEventRead]
    total: int
    limit: int
    offset: int


class ConsentPage(BaseModel):
    items: list[ConsentEventRead]
    total: int
    limit: int
    offset: int


async def _lock_operator_governance(db: AsyncSession) -> None:
    """Serialize owner/account mutations across API replicas on PostgreSQL."""
    if db.get_bind().dialect.name == "postgresql":
        await db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
            {"lock_key": "njira:operator-governance"},
        )


async def _assert_current_owner(db: AsyncSession, actor: OperatorPrincipal) -> None:
    current = (await db.execute(
        select(Operator)
        .where(Operator.id == actor.id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )).scalar_one_or_none()
    if current is None or not current.is_active or current.role != "owner":
        raise HTTPException(status_code=403, detail="Owner permission is no longer active.")


@operator_router.get("", response_model=list[OperatorRead], dependencies=[Depends(require_owner)])
async def list_operators(db: AsyncSession = Depends(get_db)):
    return (await db.execute(
        select(Operator).order_by(Operator.created_at, Operator.email)
    )).scalars().all()


@operator_router.post("", response_model=OperatorRead, status_code=201)
async def create_operator(
    payload: OperatorCreate,
    request: Request,
    actor: OperatorPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    email = str(payload.email).lower()
    await db.rollback()
    async with db.begin():
        await _lock_operator_governance(db)
        await _assert_current_owner(db, actor)
        existing = (await db.execute(
            select(Operator.id).where(Operator.email == email)
        )).scalar_one_or_none()
        if existing:
            raise HTTPException(
                status_code=409,
                detail="An operator with this email already exists.",
            )

        operator = Operator(
            email=email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=payload.role,
            is_active=True,
        )
        db.add(operator)
        try:
            await db.flush()
        except IntegrityError:
            raise HTTPException(status_code=409, detail="An operator with this email already exists.") from None
        await record_audit(
            db, actor,
            action="operator.created",
            entity_type="operator",
            entity_id=operator.id,
            details={"email": operator.email, "role": operator.role},
            request=request,
        )
    await db.refresh(operator)
    return operator


@operator_router.patch("/{operator_id}", response_model=OperatorRead)
async def update_operator(
    operator_id: str,
    payload: OperatorUpdate,
    request: Request,
    actor: OperatorPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    await db.rollback()
    async with db.begin():
        # Lock before reading the owner count. Requests that passed their auth
        # dependency concurrently are still serialized against committed state.
        await _lock_operator_governance(db)
        await _assert_current_owner(db, actor)
        target = (await db.execute(
            select(Operator).where(Operator.id == operator_id).with_for_update()
        )).scalar_one_or_none()
        if target is None:
            raise HTTPException(status_code=404, detail="Operator not found.")

        old_role, old_active = target.role, target.is_active
        next_role = payload.role if payload.role is not None else target.role
        next_active = payload.is_active if payload.is_active is not None else target.is_active

        if target.id == actor.id and (next_role != "owner" or not next_active):
            raise HTTPException(
                status_code=409,
                detail="You cannot remove or deactivate your own owner access.",
            )

        loses_owner = target.role == "owner" and target.is_active and (
            next_role != "owner" or not next_active
        )
        if loses_owner:
            active_owner_ids = (await db.execute(
                select(Operator.id)
                .where(Operator.role == "owner", Operator.is_active.is_(True))
                .order_by(Operator.id)
                .with_for_update()
            )).scalars().all()
            if len(active_owner_ids) <= 1:
                raise HTTPException(
                    status_code=409,
                    detail="At least one active owner account must remain.",
                )

        security_changed = (
            payload.password is not None
            or (payload.role is not None and payload.role != old_role)
            or (payload.is_active is not None and payload.is_active != old_active)
        )
        changed = {}
        revoke_sessions = False
        if payload.full_name is not None:
            target.full_name = payload.full_name
            changed["full_name"] = True
        if payload.password is not None:
            target.password_hash = hash_password(payload.password)
            changed["password_reset"] = True
            revoke_sessions = True
        if payload.role is not None:
            target.role = payload.role
            changed["role"] = {"from": old_role, "to": target.role}
            if next_role != old_role:
                revoke_sessions = True
        if payload.is_active is not None:
            target.is_active = payload.is_active
            changed["is_active"] = {"from": old_active, "to": target.is_active}
            if next_active != old_active:
                revoke_sessions = True
        if revoke_sessions:
            target.token_version += 1

        if security_changed:
            target.token_version += 1
            changed["sessions_revoked"] = True

        await record_audit(
            db, actor,
            action="operator.updated",
            entity_type="operator",
            entity_id=target.id,
            details=changed,
            request=request,
        )
    await db.refresh(target)
    return target


@operator_router.get("/me", response_model=OperatorRead)
async def read_current_operator(
    actor: OperatorPrincipal = Depends(require_operator),
    db: AsyncSession = Depends(get_db),
):
    operator = await db.get(Operator, actor.id)
    if operator is None:
        raise HTTPException(status_code=404, detail="Operator not found.")
    return operator


@audit_router.get("", response_model=AuditPage)
async def list_audit_events(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    entity_type: str | None = Query(None, min_length=1, max_length=48),
    actor_email: str | None = Query(None, min_length=3, max_length=254),
    actor: OperatorPrincipal = Depends(require_operator),
    db: AsyncSession = Depends(get_db),
):
    if actor.role not in {"owner", "auditor"}:
        raise HTTPException(status_code=403, detail="Audit review permission required.")
    statement = select(AuditEvent)
    count_statement = select(func.count()).select_from(AuditEvent)
    conditions = []
    if entity_type:
        conditions.append(AuditEvent.entity_type == entity_type)
    if actor_email:
        conditions.append(AuditEvent.actor_email == actor_email.strip().lower())
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)
    items = (await db.execute(
        statement.order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc())
        .limit(limit).offset(offset)
    )).scalars().all()
    total = await db.scalar(count_statement)
    return AuditPage(items=items, total=total or 0, limit=limit, offset=offset)


@consent_router.get("", response_model=ConsentPage)
async def list_consent_events(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    phone: str | None = Query(None, min_length=8, max_length=20),
    purpose: Literal["transactional_sms", "load_alerts"] | None = None,
    actor: OperatorPrincipal = Depends(require_operator),
    db: AsyncSession = Depends(get_db),
):
    if actor.role not in {"owner", "auditor"}:
        raise HTTPException(status_code=403, detail="Consent review permission required.")
    statement = select(ConsentEvent)
    count_statement = select(func.count()).select_from(ConsentEvent)
    conditions = []
    if phone:
        conditions.append(ConsentEvent.phone == phone)
    if purpose:
        conditions.append(ConsentEvent.purpose == purpose)
    if conditions:
        statement = statement.where(*conditions)
        count_statement = count_statement.where(*conditions)
    items = (await db.execute(
        statement.order_by(ConsentEvent.occurred_at.desc(), ConsentEvent.id.desc())
        .limit(limit).offset(offset)
    )).scalars().all()
    total = await db.scalar(count_statement)
    return ConsentPage(items=items, total=total or 0, limit=limit, offset=offset)


router.include_router(operator_router)
router.include_router(audit_router)
router.include_router(consent_router)
