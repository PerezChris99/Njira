from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import require_admin
from app.db import get_db
from app.models.call import Call
from app.models.load import Load
from app.models.reservation import Reservation

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(require_admin)])

@router.get("/summary")
async def dashboard_summary(db: AsyncSession = Depends(get_db)):
    total_loads = (await db.execute(select(func.count()).select_from(Load))).scalar_one()
    open_loads = (await db.execute(select(func.count()).select_from(Load).where(Load.status == "open"))).scalar_one()
    reserved_loads = (await db.execute(select(func.count()).select_from(Load).where(Load.status == "reserved"))).scalar_one()
    confirmed_loads = (await db.execute(select(func.count()).select_from(Load).where(Load.status == "confirmed"))).scalar_one()
    cancelled_loads = (await db.execute(select(func.count()).select_from(Load).where(Load.status == "cancelled"))).scalar_one()
    total_calls = (await db.execute(select(func.count()).select_from(Call))).scalar_one()
    reservations = (await db.execute(select(func.count()).select_from(Reservation))).scalar_one()
    matched = (await db.execute(select(func.count()).select_from(Call).where(Call.outcome.in_(["matched", "reserved"])))).scalar_one()
    return {
        "loads_total": total_loads, "loads_open": open_loads, "loads_reserved": reserved_loads,
        "loads_confirmed": confirmed_loads, "loads_cancelled": cancelled_loads,
        "calls_total": total_calls, "reservations_total": reservations,
        "match_rate": round((matched / total_calls) * 100, 1) if total_calls else 0,
    }
