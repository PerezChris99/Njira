import asyncio
import logging
from app.config import get_settings
from app.db import SessionLocal
from app.services.sms_service import dispatch_pending_sms

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("njira.sms_worker")
settings = get_settings()

async def run() -> None:
    logger.info("Njira SMS outbox worker started")
    while True:
        try:
            if not settings.twilio_account_sid or not settings.twilio_auth_token or (
                not settings.twilio_phone_number and not settings.twilio_messaging_service_sid
            ):
                await asyncio.sleep(60)
                continue
            async with SessionLocal() as db:
                submitted = await dispatch_pending_sms(db, limit=25)
            if submitted:
                logger.info("Submitted %s SMS messages to Twilio", submitted)
            await asyncio.sleep(2 if submitted else 5)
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
