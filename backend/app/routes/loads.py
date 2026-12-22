from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin
from app.db import get_db
from app.models.load import Load
from app.models.reservation import Reservation
from app.schemas.load import LoadCreate, LoadPage, LoadRead
from app.services.load_service import cancel_load as cancel_load_record
from app.services.load_service import create_load, expire_open_loads, list_loads
from app.time_utils import as_utc

router = APIRouter(prefix="/api/loads", tags=["loads"], dependencies=[Depends(require_admin)])


@router.get("", response_model=LoadPage)
async def get_loads(
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    status: str | None = Query(None, pattern="^(open|reserved|confirmed|cancelled|expired)$"),
    db: AsyncSession = Depends(get_db),
):
    rows, total = await list_loads(db, limit, offset, status)
    return LoadPage(items=rows, total=total, limit=limit, offset=offset)


@router.post("", response_model=LoadRead, status_code=201)
async def post_load(
    payload: LoadCreate,
    idempotency_key: str = Header(
        ...,
        alias="Idempotency-Key",
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]{8,128}$",
    ),
    db: AsyncSession = Depends(get_db),
):
    return await create_load(db, payload, idempotency_key)


@router.get("/{load_id}", response_model=LoadRead)
async def get_load_by_id(load_id: str, db: AsyncSession = Depends(get_db)):
    await expire_open_loads(db)
    load = await db.get(Load, load_id)
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    return load


@router.post("/{load_id}/confirm", response_model=LoadRead)
async def confirm_load(load_id: str, db: AsyncSession = Depends(get_db)):
    await db.rollback()
    async with db.begin():
        load = (await db.execute(
            select(Load).where(Load.id == load_id).with_for_update()
        )).scalar_one_or_none()
        if load is None:
            raise HTTPException(status_code=404, detail="Load not found")
        if load.status not in {"reserved", "confirmed"}:
            raise HTTPException(status_code=409, detail="Only reserved loads can be confirmed")

        reservation = (await db.execute(
            select(Reservation).where(Reservation.load_id == load_id).with_for_update()
        )).scalar_one_or_none()
        if reservation is None:
            raise HTTPException(status_code=409, detail="Reservation record is missing")
        if reservation.status not in {"reserved", "confirmed"}:
            raise HTTPException(status_code=409, detail="The reservation is not confirmable")

        if load.status == "confirmed" and reservation.status == "confirmed":
            pass  # Idempotent operator replay.
        elif load.status == "reserved" and reservation.status == "reserved":
            if as_utc(load.pickup_date) <= datetime.now(timezone.utc):
                raise HTTPException(status_code=409, detail="Pickup time has passed; this reservation cannot be confirmed")
            load.status = "confirmed"
            reservation.status = "confirmed"
            reservation.confirmed_at = datetime.now(timezone.utc)
        else:
            raise HTTPException(
                status_code=409,
                detail="Load and reservation states are inconsistent; investigate before confirming.",
            )
    await db.refresh(load)
    return load


@router.post("/{load_id}/cancel", response_model=LoadRead)
async def cancel_load(load_id: str, db: AsyncSession = Depends(get_db)):
    return await cancel_load_record(db, load_id)
