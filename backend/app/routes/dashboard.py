from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.services.load_service import expire_open_loads
from app.auth import require_operator
from app.db import get_db
from app.models.call import Call
from app.models.load import Load
from app.models.reservation import Reservation
from app.models.sms import SmsLog

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"], dependencies=[Depends(require_operator)])

async def _count(db: AsyncSession, model, *conditions):
    statement = select(func.count()).select_from(model)
    if conditions:
        statement = statement.where(*conditions)
    return (await db.execute(statement)).scalar_one()

@router.get("/summary")
async def dashboard_summary(db: AsyncSession = Depends(get_db)):
    await expire_open_loads(db)
    total_loads = await _count(db, Load)
    open_loads = await _count(db, Load, Load.status == "open")
    reserved_loads = await _count(db, Load, Load.status == "reserved")
    confirmed_loads = await _count(db, Load, Load.status == "confirmed")
    cancelled_loads = await _count(db, Load, Load.status == "cancelled")
    expired_loads = await _count(db, Load, Load.status == "expired")
    completed_loads = await _count(db, Load, Load.status == "completed")
    no_show_loads = await _count(db, Load, Load.status == "no_show")
    disputed_loads = await _count(db, Load, Load.status == "disputed")
    total_calls = await _count(db, Call)
    reservations = await _count(db, Reservation)
    matched = await _count(db, Call, Call.outcome.in_(["matched", "reserved"]))
    sms_pending = await _count(db, SmsLog, SmsLog.status.in_(["pending", "submitting", "sending", "scheduled", "queued", "accepted"]))
    sms_failed = await _count(db, SmsLog, SmsLog.status.in_(["failed", "undelivered", "uncertain"]))
    sms_delivered = await _count(db, SmsLog, SmsLog.status.in_(["delivered", "read"]))
    return {
        "loads_total":total_loads,
        "loads_open":open_loads,
        "loads_reserved":reserved_loads,
        "loads_confirmed":confirmed_loads,
        "loads_cancelled":cancelled_loads,
        "loads_expired":expired_loads,
        "loads_completed":completed_loads,
        "loads_no_show":no_show_loads,
        "loads_disputed":disputed_loads,
        "calls_total":total_calls,
        "reservations_total":reservations,
        "match_rate":round((matched / total_calls) * 100, 1) if total_calls else 0,
        "sms_pending":sms_pending,
        "sms_failed":sms_failed,
        "sms_delivered":sms_delivered,
    }
