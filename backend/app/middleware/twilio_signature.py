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
    validator = RequestValidator(settings.twilio_auth_token)
    if not validator.validate(_external_url(request), form, signature):
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")

def validate_websocket(websocket: WebSocket) -> bool:
    if not settings.twilio_validate_signature and settings.is_development:
        return True
    signature = websocket.headers.get("x-twilio-signature")
    if not settings.twilio_auth_token or not signature:
        return False
    url = str(websocket.url).replace("ws://", "http://", 1).replace("wss://", "https://", 1)
    validator = RequestValidator(settings.twilio_auth_token)
    return validator.validate(url, {}, signature)
