from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import OperatorPrincipal, require_dispatcher, require_operator, require_owner
from app.db import get_db
from app.models.privacy_request import PrivacyRequest
from app.schemas.privacy import (
    PrivacyIdentityVerificationRequest,
    PrivacyRequestCreate,
    PrivacyRequestUpdate,
)
from app.services.audit_service import record_audit
from app.services.privacy_service import anonymize_subject, build_subject_export, mask_phone
from app.services.sms_consent_service import lock_sms_phone

router = APIRouter(prefix="/api/privacy/requests", tags=["privacy"])


class PrivacyRequestPage(BaseModel):
    items: list[dict]
    total: int
    limit: int
    offset: int


def _serialize_request(row: PrivacyRequest) -> dict:
    return {
        "id": row.id,
        "subject_phone": mask_phone(row.subject_phone),
        "request_type": row.request_type,
        "status": row.status,
        "channel": row.channel,
        "requester_notes": row.requester_notes,
        "decision_notes": row.decision_notes,
        "received_by_operator_id": row.received_by_operator_id,
        "identity_verified_at": row.identity_verified_at,
        "identity_verification_method": row.identity_verification_method,
        "identity_verification_reference": row.identity_verification_reference,
        "identity_verified_by_operator_id": row.identity_verified_by_operator_id,
        "completed_at": row.completed_at,
        "suppression_record_retained": row.suppression_record_retained,
        "created_at": row.created_at,
    }


@router.get("", response_model=PrivacyRequestPage)
async def list_privacy_requests(
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str | None = Query(None, pattern="^(received|in_review|fulfilled|rejected)$"),
    actor: OperatorPrincipal = Depends(require_operator),
    db: AsyncSession = Depends(get_db),
):
    if actor.role not in {"owner", "auditor"}:
        raise HTTPException(status_code=403, detail="Privacy request review permission required.")
    statement = select(PrivacyRequest)
    count_statement = select(func.count()).select_from(PrivacyRequest)
    if status:
        statement = statement.where(PrivacyRequest.status == status)
        count_statement = count_statement.where(PrivacyRequest.status == status)
    rows = (await db.execute(
        statement.order_by(PrivacyRequest.created_at.desc(), PrivacyRequest.id.desc())
        .limit(limit).offset(offset)
    )).scalars().all()
    total = await db.scalar(count_statement)
    return PrivacyRequestPage(
        items=[_serialize_request(row) for row in rows],
        total=total or 0,
        limit=limit,
        offset=offset,
    )


@router.post("", status_code=201)
async def create_privacy_request(
    payload: PrivacyRequestCreate,
    request: Request,
    actor: OperatorPrincipal = Depends(require_dispatcher),
    db: AsyncSession = Depends(get_db),
):
    row = PrivacyRequest(
        subject_phone=payload.subject_phone,
        request_type=payload.request_type,
        status="received",
        channel=payload.channel,
        requester_notes=payload.requester_notes,
        received_by_operator_id=actor.id,
    )
    db.add(row)
    await db.flush()
    await record_audit(
        db,
        actor,
        action="privacy.request.received",
        entity_type="privacy_request",
        entity_id=row.id,
        details={"request_type": row.request_type, "channel": row.channel},
        request=request,
    )
    await db.commit()
    await db.refresh(row)
    return _serialize_request(row)


@router.post("/{request_id}/verify")
async def verify_privacy_request_identity(
    request_id: str,
    payload: PrivacyIdentityVerificationRequest,
    request: Request,
    actor: OperatorPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    await db.rollback()
    async with db.begin():
        row = (await db.execute(
            select(PrivacyRequest).where(PrivacyRequest.id == request_id).with_for_update()
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Privacy request not found.")
        if row.status in {"fulfilled", "rejected"}:
            raise HTTPException(status_code=409, detail="A closed privacy request cannot be verified.")
        row.identity_verified_at = datetime.now(timezone.utc)
        row.identity_verification_method = payload.verification_method
        row.identity_verification_reference = payload.evidence_reference
        row.identity_verified_by_operator_id = actor.id
        row.status = "in_review"
        await record_audit(
            db,
            actor,
            action="privacy.request.identity_verified",
            entity_type="privacy_request",
            entity_id=row.id,
            details={
                "request_type": row.request_type,
                "verification_method": payload.verification_method,
                "evidence_reference": payload.evidence_reference,
            },
            request=request,
        )
    await db.refresh(row)
    return _serialize_request(row)


@router.get("/{request_id}/export")
async def export_subject_data(
    request_id: str,
    request: Request,
    actor: OperatorPrincipal = Depends(require_operator),
    db: AsyncSession = Depends(get_db),
):
    if actor.role not in {"owner", "auditor"}:
        raise HTTPException(status_code=403, detail="Privacy export permission required.")

    await db.rollback()
    async with db.begin():
        # Serialize export, rejection and erasure decisions for this case. A replay
        # after a successful export observes the committed terminal status.
        row = (await db.execute(
            select(PrivacyRequest)
            .where(PrivacyRequest.id == request_id)
            .with_for_update()
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Privacy request not found.")
        if row.request_type != "access" or not row.subject_phone:
            raise HTTPException(status_code=409, detail="This request is not an open access request.")
        if (
            row.identity_verified_at is None
            or row.identity_verification_method is None
            or row.identity_verification_reference is None
            or row.identity_verified_by_operator_id is None
        ):
            raise HTTPException(
                status_code=409,
                detail="Record the identity verification method and evidence before exporting data.",
            )
        if row.status in {"fulfilled", "rejected"}:
            raise HTTPException(status_code=409, detail="This privacy request is already closed.")

        # Match call/load creation and erasure so the export is a consistent snapshot
        # of this subject's records, not a partial view during a concurrent write.
        await lock_sms_phone(db, row.subject_phone)
        export = await build_subject_export(db, row.subject_phone)
        row.status = "fulfilled"
        row.completed_at = datetime.now(timezone.utc)
        row.decision_notes = "Verified subject data export generated by Njira."
        await record_audit(
            db,
            actor,
            action="privacy.request.exported",
            entity_type="privacy_request",
            entity_id=row.id,
            details={
                "load_count": len(export["load_listings"]),
                "reservation_count": len(export["driver_reservations"]),
                "call_count": len(export["calls"]),
                "sms_count": len(export["sms_messages"]),
            },
            request=request,
        )

    return export

@router.post("/{request_id}/erase")
async def erase_subject_data(
    request_id: str,
    request: Request,
    actor: OperatorPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    row = await db.get(PrivacyRequest, request_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Privacy request not found.")
    return await anonymize_subject(db, row, actor, request)


@router.patch("/{request_id}")
async def update_privacy_request(
    request_id: str,
    payload: PrivacyRequestUpdate,
    request: Request,
    actor: OperatorPrincipal = Depends(require_owner),
    db: AsyncSession = Depends(get_db),
):
    await db.rollback()
    async with db.begin():
        row = (await db.execute(
            select(PrivacyRequest).where(PrivacyRequest.id == request_id).with_for_update()
        )).scalar_one_or_none()
        if row is None:
            raise HTTPException(status_code=404, detail="Privacy request not found.")
        if row.status in {"fulfilled", "rejected"}:
            raise HTTPException(status_code=409, detail="This privacy request is already closed.")
        if payload.status == "fulfilled" and row.request_type in {"access", "erasure"}:
            raise HTTPException(
                status_code=409,
                detail="Access requests must use the export action; erasure requests must use the guarded erase action.",
            )
        if payload.status == "fulfilled" and (
            row.identity_verified_at is None
            or row.identity_verification_method is None
            or row.identity_verification_reference is None
            or row.identity_verified_by_operator_id is None
        ):
            raise HTTPException(status_code=409, detail="Record identity verification method and evidence before fulfilling this request.")
        row.status = payload.status
        row.decision_notes = payload.decision_notes
        if payload.status in {"fulfilled", "rejected"}:
            row.completed_at = datetime.now(timezone.utc)
        await record_audit(
            db,
            actor,
            action="privacy.request.updated",
            entity_type="privacy_request",
            entity_id=row.id,
            details={"status": row.status, "decision_notes": payload.decision_notes},
            request=request,
        )
    await db.refresh(row)
    return _serialize_request(row)
