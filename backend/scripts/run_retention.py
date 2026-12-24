import asyncio
import logging

from app.db import SessionLocal
from app.services.retention_service import apply_retention

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("njira.retention")


async def main() -> None:
    async with SessionLocal() as db:
        counts = await apply_retention(db)
    logger.info("Retention run completed: %s", counts)


if __name__ == "__main__":
    asyncio.run(main())
