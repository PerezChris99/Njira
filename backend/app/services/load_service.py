from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.alert import LoadAlert
from app.models.load import Load
from app.schemas.load import LoadCreate
from app.services.matching_service import currency_for_origin, normalize_place
from app.services.sms_service import enqueue_sms

EAT = ZoneInfo("Africa/Kampala")


async def create_load(db: AsyncSession, payload: LoadCreate) -> Load:
    expected_currency = currency_for_origin(payload.origin)
    if expected_currency and payload.currency != expected_currency:
        raise HTTPException(
            status_code=422,
            detail=f"Loads originating in {payload.origin} must be priced in {expected_currency}.",
        )
    load = Load(
        **payload.model_dump(),
        origin_key=normalize_place(payload.origin),
        destination_key=normalize_place(payload.destination),
        status="open",
    )
    db.add(load)
    await db.flush()
    await db.refresh(load)
    alerts = (await db.execute(select(LoadAlert).where(
        LoadAlert.active.is_(True),
        LoadAlert.origin_key == load.origin_key,
        LoadAlert.destination_key == load.destination_key,
        LoadAlert.pickup_date == load.pickup_date.astimezone(EAT).date(),
        LoadAlert.max_weight_tonnes >= load.weight_tonnes,
        or_(LoadAlert.expires_at.is_(None), LoadAlert.expires_at > datetime.now(timezone.utc)),
    ))).scalars().all()
    for alert in alerts:
        await enqueue_sms(
            db, alert.phone,
            f"Njira load alert: {load.cargo}, {load.weight_tonnes} tonnes, {load.origin} to {load.destination}, "
            f"pickup {load.pickup_date.isoformat()}. Call Njira to reserve. Load ID {load.id}.",
            f"load-alert:{alert.id}:{load.id}",
        )
    await db.commit()
    await db.refresh(load)
    return load

async def list_loads(db: AsyncSession, limit: int = 25, offset: int = 0, status: str | None = None):
    statement, count_statement = select(Load), select(func.count()).select_from(Load)
    if status:
        statement = statement.where(Load.status == status)
        count_statement = count_statement.where(Load.status == status)
    rows = (await db.execute(
        statement.order_by(Load.created_at.desc()).limit(limit).offset(offset)
    )).scalars().all()
    total = (await db.execute(count_statement)).scalar_one()
    return rows, total

async def get_load(db: AsyncSession, load_id: str) -> Load | None:
    return (await db.execute(select(Load).where(Load.id == load_id))).scalar_one_or_none()
