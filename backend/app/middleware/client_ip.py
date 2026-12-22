from ipaddress import ip_address

from starlette.requests import Request
from starlette.websockets import WebSocket

from app.config import get_settings

settings = get_settings()


def get_client_address(connection: Request | WebSocket) -> str:
    """Return the peer IP; trust X-Forwarded-For only from configured proxy IPs."""
    peer = connection.client.host if connection.client else "unknown"
    try:
        normalized_peer = str(ip_address(peer))
    except ValueError:
        normalized_peer = peer

    if normalized_peer not in settings.trusted_proxy_ip_list:
        return normalized_peer

    forwarded = connection.headers.get("x-forwarded-for", "").split(",", 1)[0].strip()
    if not forwarded:
        return normalized_peer
    try:
        return str(ip_address(forwarded))
    except ValueError:
        return normalized_peer
