from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.call import Call

async def record_call_start(db: AsyncSession, call_sid: str, caller_phone: str) -> Call:
    existing = (await db.execute(select(Call).where(Call.call_sid == call_sid))).scalar_one_or_none()
    if existing:
        return existing
    call = Call(call_sid=call_sid, caller_phone=caller_phone or "unknown", outcome="in_progress")
    db.add(call)
    try:
        await db.commit()
    except Exception:
        await db.rollback()
        existing = (await db.execute(select(Call).where(Call.call_sid == call_sid))).scalar_one_or_none()
        if existing is None:
            raise
        return existing
    await db.refresh(call)
    return call

async def update_call(db: AsyncSession, call_sid: str, **values) -> None:
    call = (await db.execute(select(Call).where(Call.call_sid == call_sid))).scalar_one_or_none()
    if call is None:
        return
    for key, value in values.items():
        if hasattr(call, key):
            setattr(call, key, value)
    await db.commit()

async def list_calls(db: AsyncSession, limit: int = 25, offset: int = 0):
    rows = (await db.execute(select(Call).order_by(Call.created_at.desc()).limit(limit).offset(offset))).scalars().all()
    total = (await db.execute(select(func.count()).select_from(Call))).scalar_one()
    return rows, total
