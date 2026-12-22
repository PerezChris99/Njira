from fastapi import HTTPException, Request, WebSocket
from twilio.request_validator import RequestValidator
from app.config import get_settings

settings = get_settings()

def _external_url(request: Request) -> str:
    scheme = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host", request.headers.get("host", request.url.netloc))
    return f"{scheme}://{host}{request.url.path}" + (f"?{request.url.query}" if request.url.query else "")

def validate_webhook(request: Request, form: dict, signature: str | None) -> None:
    if not settings.twilio_validate_signature and settings.is_development:
        return
    if not settings.twilio_auth_token or not signature:
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")
    if not RequestValidator(settings.twilio_auth_token).validate(_external_url(request), form, signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

def validate_websocket(websocket: WebSocket) -> bool:
    if not settings.twilio_validate_signature and settings.is_development:
        return True
    signature = websocket.headers.get("x-twilio-signature")
    if not settings.twilio_auth_token or not signature or not settings.public_base_url.startswith("https://"):
        return False
    # ConversationRelay signs the exact WSS URL supplied in the TwiML, not an HTTPS translation.
    url = settings.public_base_url.rstrip("/").replace("https://", "wss://", 1) + websocket.url.path
    if websocket.url.query:
        url += "?" + websocket.url.query
    return RequestValidator(settings.twilio_auth_token).validate(url, {}, signature)
