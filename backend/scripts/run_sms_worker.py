import asyncio
import logging
from app.db import SessionLocal
from app.services.sms_service import dispatch_pending_sms

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("njira.sms_worker")

async def run() -> None:
    logger.info("Njira SMS outbox worker started")
    while True:
        try:
            async with SessionLocal() as db:
                delivered_to_provider = await dispatch_pending_sms(db, limit=25)
            if delivered_to_provider:
                logger.info("Submitted %s SMS messages to Twilio", delivered_to_provider)
            await asyncio.sleep(2 if delivered_to_provider else 5)
        except asyncio.CancelledError:
            raise
        except Exception:
            logger.exception("SMS worker cycle failed")
            await asyncio.sleep(10)

if __name__ == "__main__":
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        logger.info("Njira SMS outbox worker stopped")
