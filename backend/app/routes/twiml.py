from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from app.config import get_settings
from app.middleware.rate_limit import limiter
from app.middleware.twilio_signature import validate_webhook

router = APIRouter(tags=["twilio"])
settings = get_settings()

@router.post("/twiml")
@limiter.limit(f"{settings.rate_limit_per_minute}/minute")
async def twiml(request: Request):
    form = dict(await request.form())
    validate_webhook(request, form, request.headers.get("x-twilio-signature"))
    if not settings.public_base_url.startswith("https://"):
        raise HTTPException(status_code=503, detail="PUBLIC_BASE_URL must be configured with HTTPS")
    base = settings.public_base_url.rstrip("/")
    ws_url = base.replace("https://", "wss://", 1) + "/ws"
    action_url = base + "/twiml/complete"
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<Response><Connect action="{action_url}"><ConversationRelay '
        f'url="{ws_url}" welcomeGreeting="Njira. Where are you empty?" '
        'language="en-US" interruptible="speech" applicationReconnect="true" />'
        '</Connect></Response>'
    )
    return Response(content=xml, media_type="application/xml")
