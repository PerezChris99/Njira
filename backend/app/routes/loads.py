from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import require_admin
from app.db import get_db
from app.models.reservation import Reservation
from app.schemas.load import LoadCreate, LoadPage, LoadRead
from app.services.load_service import create_load, get_load, list_loads

router = APIRouter(prefix="/api/loads", tags=["loads"], dependencies=[Depends(require_admin)])

@router.get("", response_model=LoadPage)
async def get_loads(limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0),
                    status: str | None = Query(None, pattern="^(open|reserved|confirmed|cancelled)$"),
                    db: AsyncSession = Depends(get_db)):
    rows, total = await list_loads(db, limit, offset, status)
    return LoadPage(items=rows, total=total, limit=limit, offset=offset)

@router.post("", response_model=LoadRead, status_code=201)
async def post_load(payload: LoadCreate, db: AsyncSession = Depends(get_db)):
    return await create_load(db, payload)

@router.get("/{load_id}", response_model=LoadRead)
async def get_load_by_id(load_id: str, db: AsyncSession = Depends(get_db)):
    load = await get_load(db, load_id)
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    return load

@router.post("/{load_id}/confirm", response_model=LoadRead)
async def confirm_load(load_id: str, db: AsyncSession = Depends(get_db)):
    load = await get_load(db, load_id)
    if not load:
        raise HTTPException(status_code=404, detail="Load not found")
    if load.status == "confirmed":
        return load
    if load.status != "reserved":
        raise HTTPException(status_code=409, detail="Only reserved loads can be confirmed")
    async with db.begin():
        reservation = (await db.execute(
            select(Reservation).where(Reservation.load_id == load_id).with_for_update()
        )).scalar_one_or_none()
        if reservation is None:
            raise HTTPException(status_code=409, detail="Reservation record is missing")
        if load.status == "reserved":
            load.status = "confirmed"
            reservation.status = "confirmed"
            reservation.confirmed_at = datetime.now(timezone.utc)
    await db.refresh(load)
    return load
