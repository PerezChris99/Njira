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
PLACE_CURRENCIES = {
    **{place: "UGX" for place in (
        "kampala", "gulu", "mbale", "mbarara", "jinja", "lira", "fort portal", "arua",
        "mukono", "masaka", "entebbe"
    )},
    **{place: "KES" for place in (
        "mombasa", "nairobi", "eldoret", "kisumu", "nakuru", "thika", "malaba", "busia"
    )},
    "kigali": "RWF",
    **{place: "TZS" for place in ("kigoma", "dar es salaam")},
}

def normalize_place(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9 ]", " ", value.lower())
    normalized = " ".join(normalized.split())
    return PLACE_ALIASES.get(normalized, normalized)

def currency_for_origin(value: str) -> str | None:
    return PLACE_CURRENCIES.get(normalize_place(value))

async def find_best_load(db: AsyncSession, origin: str, destination: str, capacity_tonnes: float,
                         pickup_date: datetime, excluded_ids: list[str] | None = None) -> Load | None:
    origin_key, destination_key = normalize_place(origin), normalize_place(destination)
    currency = currency_for_origin(origin_key)
    if currency is None:
        return None
    start = datetime.combine(pickup_date.date(), time.min, tzinfo=pickup_date.tzinfo or timezone.utc)
    end = start + timedelta(days=1)
    # For today's search, never offer inventory whose pickup time has passed.
    search_from = max(start, datetime.now(pickup_date.tzinfo or timezone.utc))
    statement = (
        select(Load).where(
            Load.status == "open",
            Load.shipper_sms_consent.is_(True),
            Load.origin_key == origin_key,
            Load.destination_key == destination_key,
            Load.currency == currency,
            Load.weight_tonnes <= Decimal(str(capacity_tonnes)),
            Load.pickup_date >= search_from,
            Load.pickup_date < end,
        ).order_by(Load.price.desc(), Load.pickup_date.asc(), Load.created_at.asc()).limit(1)
    )
    if excluded_ids:
        statement = statement.where(Load.id.not_in(excluded_ids))
    return (await db.execute(statement)).scalars().first()
