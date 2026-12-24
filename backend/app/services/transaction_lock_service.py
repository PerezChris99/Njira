from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def lock_load_operation(db: AsyncSession, load_id: str) -> None:
    """Serialize state transitions for one load before taking recipient/row locks."""
    if db.get_bind().dialect.name == "postgresql":
        await db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 1))"),
            {"lock_key": f"njira-load-operation:{load_id}"},
        )
