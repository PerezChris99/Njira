from fastapi import HTTPException, Request, WebSocket
from twilio.request_validator import RequestValidator
from app.config import get_settings

settings = get_settings()

def _external_url(request: Request) -> str:
    # PUBLIC_BASE_URL is the canonical externally visible URL. Do not trust arbitrary
    # X-Forwarded-Host / X-Forwarded-Proto values when constructing a signature target.
    base = settings.public_base_url.rstrip("/")
    path = request.url.path
    query = f"?{request.url.query}" if request.url.query else ""
    return f"{base}{path}{query}"

def validate_webhook(request: Request, form: dict, signature: str | None) -> None:
    if not settings.twilio_validate_signature and settings.is_development:
        return
    if not settings.public_base_url.startswith("https://") or not settings.twilio_auth_token or not signature:
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")
    if not RequestValidator(settings.twilio_auth_token).validate(_external_url(request), form, signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

def validate_websocket(websocket: WebSocket) -> bool:
    if not settings.twilio_validate_signature and settings.is_development:
        return True
    signature = websocket.headers.get("x-twilio-signature")
    if not settings.twilio_auth_token or not signature or not settings.public_base_url.startswith("https://"):
        return False
    # Twilio signs the exact WSS URL provided in TwiML.
    url = settings.public_base_url.rstrip("/").replace("https://", "wss://", 1) + websocket.url.path
    if websocket.url.query:
        url += "?" + websocket.url.query
    return RequestValidator(settings.twilio_auth_token).validate(url, {}, signature)
