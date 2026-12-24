import asyncio
import logging

from app.db import SessionLocal
from app.services.reservation_hold_service import expire_stale_reservations

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("njira.reservation_worker")
POLL_INTERVAL_SECONDS = 30


async def run() -> None:
    logger.info("Njira reservation hold worker started")
    while True:
        try:
            async with SessionLocal() as db:
                expired = await expire_stale_reservations(db)
            if expired:
                logger.info("Expired %s stale reservation holds", expired)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("Reservation hold expiry cycle failed; retrying shortly")
        await asyncio.sleep(POLL_INTERVAL_SECONDS)


if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        logger.info("Reservation hold worker stopped")
