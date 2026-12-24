from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.auth import OperatorPrincipal, require_operator
from app.db import get_db
from app.models.call import Call
from app.schemas.call import CallPage, CallRead
from app.services.call_log_service import list_calls

router = APIRouter(prefix="/api/calls", tags=["calls"], dependencies=[Depends(require_operator)])

@router.get("", response_model=CallPage)
async def get_calls(limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0),
                    db: AsyncSession = Depends(get_db)):
    rows, total = await list_calls(db, limit, offset)
    return CallPage(items=rows, total=total, limit=limit, offset=offset)

@router.get("/{call_id}", response_model=CallRead)
async def get_call(call_id: str, db: AsyncSession = Depends(get_db)):
    call = (await db.execute(select(Call).where(Call.id == call_id))).scalar_one_or_none()
    if call is None:
        raise HTTPException(status_code=404, detail="Call not found")
    return call
