from slowapi import Limiter
from app.middleware.client_ip import get_client_address

from app.config import get_settings

settings = get_settings()

# Shared Redis storage keeps login and webhook limits consistent across API replicas.
# With no in-memory fallback, a Redis outage fails closed rather than disabling the limits.
limiter = Limiter(
    key_func=get_client_address,
    default_limits=[],
    storage_uri=settings.redis_url,
    key_prefix="njira",
)
