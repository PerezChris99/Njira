import re
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.load import Load

PLACE_ALIASES = {
    "kampala": "kampala", "gulu": "gulu", "mbale": "mbale", "mbarara": "mbarara",
    "jinja": "jinja", "lira": "lira", "fort portal": "fort portal", "arua": "arua",
    "mukono": "mukono", "masaka": "masaka", "entebbe": "entebbe",
    "mombasa": "mombasa", "nairobi": "nairobi", "eldoret": "eldoret",
    "kisumu": "kisumu", "nakuru": "nakuru", "thika": "thika", "malaba": "malaba",
    "busia": "busia", "kigali": "kigali", "kigoma": "kigoma", "dar es salaam": "dar es salaam",
}

def normalize_place(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9 ]", " ", value.lower())
    normalized = " ".join(normalized.split())
    return PLACE_ALIASES.get(normalized, normalized)

async def find_best_load(db: AsyncSession, origin: str, destination: str, capacity_tonnes: float,
                         pickup_date: datetime, excluded_ids: list[str] | None = None) -> Load | None:
    origin_key, destination_key = normalize_place(origin), normalize_place(destination)
    start = datetime.combine(pickup_date.date(), time.min, tzinfo=pickup_date.tzinfo or timezone.utc)
    end = start + timedelta(days=1)
    statement = (
        select(Load).where(
            Load.status == "open", Load.origin_key == origin_key,
            Load.destination_key == destination_key,
            Load.weight_tonnes <= Decimal(str(capacity_tonnes)),
            Load.pickup_date >= start, Load.pickup_date < end,
        ).order_by(Load.price.desc(), Load.pickup_date.asc(), Load.created_at.asc()).limit(1)
    )
    if excluded_ids:
        statement = statement.where(Load.id.not_in(excluded_ids))
    return (await db.execute(statement)).scalars().first()
