from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import OperatorPrincipal, require_dispatcher, require_operator
from app.db import get_db
from app.models.load import Load
from app.models.reservation import Reservation
from app.schemas.load import LoadCreate, LoadPage, LoadRead
from app.schemas.reservation import (
    LoadCancellationRequest,
    ReservationReasonRequest,
    ReservationResolutionRequest,
)
from app.services.audit_service import record_audit
from app.services.load_service import cancel_load as cancel_load_record
from app.services.load_service import create_load, expire_open_loads, list_loads
from app.services.reservation_lifecycle_service import transition_reservation
from app.services.reservation_hold_service import expire_stale_reservation_holds
from app.time_utils import as_utc

router = APIRouter(prefix="/api/loads", tags=["loads"])


@router.get("", response_model=LoadPage)
async def get_loads(
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str | None = Query(
        None,
        pattern="^(open|reserved|confirmed|cancelled|expired|completed|no_show|disputed)$",
    ),
    _actor: OperatorPrincipal = Depends(require_operator),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await list_loads(db, limit, offset, status)
    return LoadPage(items=rows, total=total, limit=limit, offset=offset)


@router.post("", response_model=LoadRead, status_code=201)
async def post_load(
    payload: LoadCreate,
    request: Request,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]{8,128}$",
    ),
    actor: OperatorPrincipal = Depends(require_dispatcher),
    db: AsyncSession = Depends(get_db),
):
    return await create_load(db, payload, idempotency_key, actor=actor, request=request)


@router.get("/{load_id}", response_model=LoadRead)
async def get_load_by_id(
    load_id: str,
    _actor: OperatorPrincipal = Depends(require_operator),
    db: AsyncSession = Depends(get_db),
):
    await expire_open_loads(db)
    load = await db.get(Load, load_id)
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    return load


@router.post("/{load_id}/confirm", response_model=LoadRead)
async def confirm_load(
    load_id: str,
    request: Request,
    actor: OperatorPrincipal = Depends(require_dispatcher),
    db: AsyncSession = Depends(get_db),
):
    expired_holds = await expire_stale_reservation_holds(db, load_id=load_id)
    if expired_holds:
        raise HTTPException(status_code=409, detail="The reservation hold expired and the listing has been released.")

    await db.rollback()
    async with db.begin():
        await lock_load_operation(db, load_id)
        load = (await db.execute(
            select(Load).where(Load.id == load_id).with_for_update()
        )).scalar_one_or_none()
        if load is None:
            raise HTTPException(status_code=404, detail="Load not found")
        if load.status not in {"reserved", "confirmed"}:
            raise HTTPException(status_code=409, detail="Only reserved loads can be confirmed")

        reservation = (await db.execute(
            select(Reservation)
            .where(
                Reservation.load_id == load_id,
                Reservation.status.in_(["reserved", "confirmed"]),
            )
            .order_by(Reservation.reserved_at.desc())
            .limit(1)
            .with_for_update()
        )).scalar_one_or_none()
        if reservation is None:
            raise HTTPException(status_code=409, detail="Reservation record is missing")
        if reservation.status not in {"reserved", "confirmed"}:
            raise HTTPException(status_code=409, detail="The reservation is not confirmable")

        if load.status == "confirmed" and reservation.status == "confirmed":
            pass  # Idempotent operator replay.
        elif load.status == "reserved" and reservation.status == "reserved":
            now = datetime.now(timezone.utc)
            if reservation.hold_expires_at is not None and as_utc(reservation.hold_expires_at) <= now:
                raise HTTPException(status_code=409, detail="The reservation hold has expired; the maintenance worker will release the listing.")
            if as_utc(load.pickup_date) <= now:
                raise HTTPException(status_code=409, detail="Pickup time has passed; this reservation cannot be confirmed")
            load.status = "confirmed"
            reservation.status = "confirmed"
            reservation.confirmed_at = datetime.now(timezone.utc)
        else:
            raise HTTPException(
                status_code=409,
                detail="Load and reservation states are inconsistent; investigate before confirming.",
            )
        await record_audit(
            db, actor,
            action="reservation.confirmed",
            entity_type="reservation",
            entity_id=reservation.id,
            details={"load_id": load.id},
            request=request,
        )
    await db.refresh(load)
    return load


@router.post("/{load_id}/cancel", response_model=LoadRead)
async def cancel_load(
    load_id: str,
    payload: LoadCancellationRequest,
    request: Request,
    actor: OperatorPrincipal = Depends(require_dispatcher),
    db: AsyncSession = Depends(get_db),
):
    return await cancel_load_record(
        db, load_id, actor=actor, request=request, reason=payload.reason
    )


@router.post("/{load_id}/complete", response_model=LoadRead)
async def complete_load(
    load_id: str,
    request: Request,
    actor: OperatorPrincipal = Depends(require_dispatcher),
    db: AsyncSession = Depends(get_db),
):
    return await transition_reservation(db, load_id, "complete", actor, request)


@router.post("/{load_id}/no-show", response_model=LoadRead)
async def mark_no_show(
    load_id: str,
    payload: ReservationReasonRequest,
    request: Request,
    actor: OperatorPrincipal = Depends(require_dispatcher),
    db: AsyncSession = Depends(get_db),
):
    return await transition_reservation(
        db, load_id, "no_show", actor, request, reason=payload.reason
    )


@router.post("/{load_id}/dispute", response_model=LoadRead)
async def open_dispute(
    load_id: str,
    payload: ReservationReasonRequest,
    request: Request,
    actor: OperatorPrincipal = Depends(require_dispatcher),
    db: AsyncSession = Depends(get_db),
):
    if len(payload.reason) < 10:
        raise HTTPException(status_code=422, detail="A dispute reason of at least ten characters is required.")
    return await transition_reservation(
        db, load_id, "dispute", actor, request, reason=payload.reason
    )


@router.post("/{load_id}/resolve-dispute", response_model=LoadRead)
async def resolve_dispute(
    load_id: str,
    payload: ReservationResolutionRequest,
    request: Request,
    actor: OperatorPrincipal = Depends(require_dispatcher),
    db: AsyncSession = Depends(get_db),
):
    return await transition_reservation(
        db,
        load_id,
        "resolve",
        actor,
        request,
        reason=payload.reason,
        outcome=payload.outcome,
    )
