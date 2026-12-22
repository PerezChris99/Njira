from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import require_admin
from app.db import get_db
from app.models.sms import SmsLog
from app.schemas.sms import SmsPage, SmsRead
from app.services.sms_service import reconcile_sms

router = APIRouter(prefix="/api/sms", tags=["sms"], dependencies=[Depends(require_admin)])


@router.get("", response_model=SmsPage)
async def list_sms(
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(
        select(SmsLog).order_by(SmsLog.created_at.desc(), SmsLog.id.desc()).limit(limit).offset(offset)
    )).scalars().all()
    total = (await db.execute(select(func.count()).select_from(SmsLog))).scalar_one()
    # Never expose message bodies, recipient phone numbers or raw provider errors.
    return SmsPage(items=rows, total=total, limit=limit, offset=offset)


@router.post("/{outbox_id}/reconcile", response_model=SmsRead)
async def reconcile_sms_status(
    outbox_id: str,
    db: AsyncSession = Depends(get_db),
):
    return await reconcile_sms(db, outbox_id)
