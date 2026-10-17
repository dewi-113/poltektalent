"""Simple cache-backed rate limiting for non-login endpoints.

Each protected endpoint is identified by a short ``name`` (e.g. ``"register"``)
that maps to a budget in ``settings.RATE_LIMITS``::

    RATE_LIMITS = {
        "register": {"ip": "5/3600"},          # 5 requests / hour / IP
        "lamar": {"user": "30/3600", "ip": "60/3600"},
    }

The counter is kept in Django's default cache. When any configured scope is
exceeded the request is rejected with HTTP 429 and a ``rate_limited`` event is
written (with ``endpoint``, ``ip`` and ``user_id``) for the SIEM.

This is deliberately lightweight (fixed window) — it complements, not replaces,
a WAF / reverse-proxy limiter. Everything is env-tunable via ``RATE_LIMITS``.
"""
from functools import wraps

from django.conf import settings
from django.core.cache import caches
from django.http import HttpResponse

from core.security_logger import get_client_ip, log_event

# HTTP 429 body: short, generic, no information leak.
_TOO_MANY_MESSAGE = b"Terlalu banyak permintaan. Silakan coba lagi nanti."


def _parse_rule(rule):
    """Parse a ``"count/window"`` string into ``(count, window_seconds)``."""
    try:
        count, window = str(rule).split("/", 1)
        count = int(count)
        window = int(window)
    except (ValueError, AttributeError):
        return None
    if count <= 0 or window <= 0:
        return None
    return count, window


def _cache():
    # Use the dedicated cache when provided, else Django's default cache.
    alias = getattr(settings, "RATE_LIMIT_CACHE", "default")
    try:
        return caches[alias]
    except Exception:  # pragma: no cover - misconfigured alias
        return caches["default"]


def _hit(key, window):
    """Increment ``key`` within ``window`` seconds and return the new count."""
    cache = _cache()
    # ``add`` only succeeds for the first request in the window; it also sets
    # the TTL atomically. Subsequent calls bump the existing counter.
    if cache.add(key, 1, window):
        return 1
    try:
        return cache.incr(key)
    except ValueError:
        # Key expired between add() and incr() (or a backend without incr).
        cache.set(key, 1, window)
        return 1


def _scopes_for(request):
    """Yield ``(scope, identity)`` pairs configured for this request."""
    user = getattr(request, "user", None)
    user_key = None
    if user is not None and getattr(user, "is_authenticated", False):
        user_key = f"user:{user.pk}"
    ip = get_client_ip(request)
    ip_key = f"ip:{ip}" if ip else None
    return user_key, ip_key


def rate_limit(name, methods=("POST",)):
    """Decorate a view to enforce the ``settings.RATE_LIMITS[name]`` budget."""

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if (
                getattr(settings, "RATE_LIMIT_ENABLED", True)
                and request.method in methods
            ):
                budget = (getattr(settings, "RATE_LIMITS", {}) or {}).get(name)
                user_key, ip_key = _scopes_for(request)
                for scope, rule in (budget or {}).items():
                    parsed = _parse_rule(rule)
                    if not parsed:
                        continue
                    limit, window = parsed
                    identity = user_key if scope == "user" else ip_key
                    if not identity:
                        continue
                    key = f"ratelimit:{name}:{identity}"
                    if _hit(key, window) > limit:
                        # Log once here (rich context); the middleware skips its
                        # generic 429 handler for this request.
                        log_event(
                            "rate_limited",
                            level="warning",
                            request=request,
                            user=getattr(request, "user", None),
                            endpoint=name,
                            scope=scope,
                            limit=limit,
                            window_seconds=window,
                            status_code=429,
                        )
                        request._rate_limit_logged = True
                        response = HttpResponse(
                            _TOO_MANY_MESSAGE,
                            status=429,
                            content_type="text/plain; charset=utf-8",
                        )
                        response["Retry-After"] = str(window)
                        return response
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
