from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import OperatorPrincipal, require_operator
from app.db import get_db
from app.services.operations_service import get_operations_health

router = APIRouter(
    prefix="/api/operations",
    tags=["operations"],
    dependencies=[Depends(require_operator)],
)


@router.get("/health")
async def operations_health(
    _actor: OperatorPrincipal = Depends(require_operator),
    db: AsyncSession = Depends(get_db),
):
    return await get_operations_health(db)
