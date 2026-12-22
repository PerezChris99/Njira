from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from app.db import engine
from app.redis_client import get_redis

router = APIRouter(tags=["health"])

@router.get("/healthz")
async def healthz():
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))
        await (await get_redis()).ping()
    except Exception:
        raise HTTPException(status_code=503, detail="Dependency unavailable") from None
    return {"status": "ok", "database": "ok", "redis": "ok"}
