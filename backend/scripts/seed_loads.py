import asyncio
import os
import re
from datetime import datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo
from sqlalchemy import select
from app.db import SessionLocal
from app.models.load import Load
from app.services.matching_service import normalize_place

EAT = ZoneInfo("Africa/Kampala")
SEEDS = [
    ("Gulu", "Kampala", "maize", 12, 45000, "UGX", 1),
    ("Gulu", "Kampala", "sunflower seed", 8, 38000, "UGX", 1),
    ("Mbale", "Kampala", "coffee", 10, 62000, "UGX", 2),
    ("Mombasa", "Nairobi", "containerised household goods", 18, 185000, "KES", 1),
    ("Mombasa", "Nairobi", "cement", 20, 165000, "KES", 2),
    ("Eldoret", "Kisumu", "fertiliser", 14, 72000, "KES", 1),
    ("Kampala", "Kigali", "packaged food", 10, 960000, "UGX", 2),
    ("Kigali", "Kampala", "tea", 6, 710000, "RWF", 3),
    ("Jinja", "Mbarara", "steel products", 16, 88000, "UGX", 2),
    ("Nairobi", "Eldoret", "building materials", 15, 112000, "KES", 3),
    ("Fort Portal", "Arua", "beans", 9, 52000, "UGX", 3),
    ("Kisumu", "Nakuru", "fresh produce", 7, 63000, "KES", 2),
]

async def main():
    shipper_phone = os.getenv("SEED_SHIPPER_PHONE", "").strip()
    if not shipper_phone:
        raise SystemExit("Set SEED_SHIPPER_PHONE to a phone number you control before seeding.")
    if not re.fullmatch(r"\+[1-9]\d{7,14}", shipper_phone):
        raise SystemExit("SEED_SHIPPER_PHONE must be a valid international E.164 number.")
    now = datetime.now(EAT)
    created = 0
    async with SessionLocal() as db:
        for origin, destination, cargo, tonnes, price, currency, days in SEEDS:
            pickup = (now + timedelta(days=days)).replace(hour=8, minute=0, second=0, microsecond=0)
            exists = (await db.execute(select(Load).where(
                Load.origin_key == normalize_place(origin),
                Load.destination_key == normalize_place(destination),
                Load.cargo == cargo,
                Load.pickup_date == pickup,
            ))).scalar_one_or_none()
            if exists:
                continue
            db.add(Load(
                origin=origin, origin_key=normalize_place(origin),
                destination=destination, destination_key=normalize_place(destination),
                cargo=cargo, weight_tonnes=Decimal(str(tonnes)), pickup_date=pickup,
                price=Decimal(str(price)), currency=currency, shipper_phone=shipper_phone,
                shipper_name="Njira Demo Shipper", shipper_sms_consent=True, status="open",
                notes="Demo data. Replace shipper details before any live transaction.",
            ))
            created += 1
        await db.commit()
    print(f"Seed complete: {created} loads created; existing demo rows were left unchanged.")

if __name__ == "__main__":
    asyncio.run(main())
