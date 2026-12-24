import asyncio
import logging

from app.config import get_settings
from app.db import SessionLocal
from app.services.retention_service import apply_retention

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("njira.retention_worker")
settings = get_settings()
DAILY_INTERVAL_SECONDS = 24 * 60 * 60


async def run() -> None:
    logger.info(
        "Retention worker started (calls=%s days, SMS=%s days)",
        settings.call_retention_days,
        settings.sms_retention_days,
    )
    while True:
        next_delay = DAILY_INTERVAL_SECONDS
        try:
            async with SessionLocal() as db:
                counts = await apply_retention(db)
            if sum(counts.values()):
                logger.info("Retention purged records: %s", counts)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Retention cycle failed; retrying in five minutes")
            next_delay = 5 * 60
        await asyncio.sleep(next_delay)


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        logger.info("Retention worker stopped")
