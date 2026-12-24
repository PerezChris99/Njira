import asyncio
import logging

from app.config import get_settings
from app.db import SessionLocal
from app.services.reservation_hold_service import expire_stale_reservation_holds

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("njira.reservation-maintenance")


async def run_once() -> int:
    async with SessionLocal() as db:
        count = await expire_stale_reservation_holds(db)
    logger.info("Expired %d stale reservation holds.", count)
    return count


async def main() -> None:
    settings = get_settings()
    while True:
        try:
            await run_once()
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Reservation maintenance iteration failed.")
        await asyncio.sleep(settings.reservation_maintenance_interval_seconds)


if __name__ == "__main__":
    asyncio.run(main())
