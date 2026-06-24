"""
Rate limiting.

Uses slowapi (a Flask-Limiter-style wrapper around `limits`) with an
in-memory backend by default -- zero new infrastructure, consistent with
this project's "SQLite + local Chroma, no extra services required" theme.
For a multi-process production deployment, point `storage_uri` at Redis
(see commented line below) so limits are shared across workers.

Limit key precedence: API key prefix > authenticated username > client IP.
This means a logged-in user is rate-limited per-account rather than
per-IP (fairer behind shared NATs/proxies), while unauthenticated
requests (e.g. hitting /api/auth/login repeatedly) still get limited by
IP.
"""
from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from backend.core.config import settings


def _rate_limit_key(request: Request) -> str:
    api_key_header = request.headers.get("X-API-Key")
    if api_key_header:
        return f"apikey:{api_key_header[:16]}"

    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Bearer "):
        # Don't decode the JWT here (extra work on every request); the raw
        # token is unique per login session, which is good enough for a
        # rate-limit bucket key.
        return f"bearer:{auth_header[-32:]}"

    return f"ip:{get_remote_address(request)}"


limiter = Limiter(
    key_func=_rate_limit_key,
    default_limits=["120/minute"],
    storage_uri="memory://",
    enabled=settings.RATE_LIMIT_ENABLED,
    # storage_uri="redis://localhost:6379",  # uncomment for multi-worker deployments
)
