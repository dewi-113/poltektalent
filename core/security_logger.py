"""
Centralised structured security logger for Poltektalent.

Every helper writes ONE JSON object per line to the ``poltektalent.security``
logger (which fans out to a rotating file and stdout). Wazuh can tail the file
directly because each line is a self-contained JSON document.

Keys that are ALWAYS present:
    timestamp, event, level, user_id, email, role, ip, path, method, user_agent

Usage:
    from core.security_logger import log_event

    log_event("login_success", request=request, user=request.user)
    log_event("login_failed", level="warning", request=request,
              email=email, reason="bad_credentials")
"""
import json
import logging
import os
from datetime import UTC, datetime
from ipaddress import ip_address, ip_network

LOGGER_NAME = "poltektalent.security"
_logger = logging.getLogger(LOGGER_NAME)

_VALID_LEVELS = {"debug", "info", "warning", "error", "critical"}


def _is_valid_ip(value):
    try:
        ip_address(value)
        return True
    except (ValueError, TypeError):
        return False


def _trusted_proxy_networks():
    """Return the configured trusted proxy networks as ``ip_network`` objects.

    Reads ``settings.TRUSTED_PROXIES`` (a list of CIDRs) and falls back to the
    ``TRUSTED_PROXIES`` environment variable so the resolver also works in
    contexts where settings are read lazily. Invalid entries are ignored.
    """
    raw = None
    try:
        from django.conf import settings

        raw = getattr(settings, "TRUSTED_PROXIES", None)
    except Exception:  # pragma: no cover - settings should always be ready
        raw = None
    if raw is None:
        raw = os.environ.get("TRUSTED_PROXIES", "")

    if isinstance(raw, str):
        raw = raw.split(",")

    networks = []
    for item in raw or []:
        item = str(item).strip()
        if not item:
            continue
        try:
            networks.append(ip_network(item, strict=False))
        except ValueError:
            continue
    return networks


def _is_trusted_proxy(value):
    """True when ``value`` is a valid IP inside a configured proxy network."""
    if not _is_valid_ip(value):
        return False
    addr = ip_address(value)
    return any(addr in network for network in _trusted_proxy_networks())


def get_client_ip(request):
    """Return the real client IP, honouring forwarding headers *safely*.

    Forwarded client-IP headers are only trusted when the direct peer
    (``REMOTE_ADDR``) belongs to a network listed in ``TRUSTED_PROXIES``. For an
    untrusted peer any ``CF-Connecting-IP`` / ``X-Forwarded-For`` header is
    ignored entirely, so a forged header can neither spoof audit logs nor
    bypass IP-based lockouts / rate limits.

    Trust order for a trusted peer:
      1. ``CF-Connecting-IP`` (Cloudflare always sets this to the real client),
      2. ``X-Forwarded-For`` – the right-most entry that is itself *not* a
         trusted proxy (the closest hop to us that is a real client).
    """
    if request is None:
        return None
    meta = getattr(request, "META", {}) or {}

    # REMOTE_ADDR is set by the server itself and is always trustworthy.
    remote = meta.get("REMOTE_ADDR")
    if not _is_valid_ip(remote):
        return remote or None

    # Untrusted peer: never believe any forwarded header.
    if not _is_trusted_proxy(remote):
        return remote

    cf_ip = (meta.get("HTTP_CF_CONNECTING_IP") or "").strip()
    if _is_valid_ip(cf_ip):
        return cf_ip

    forwarded = meta.get("HTTP_X_FORWARDED_FOR", "")
    entries = [part.strip() for part in forwarded.split(",") if part.strip()]
    # Walk right-to-left, skipping our own trusted proxy hops.
    for candidate in reversed(entries):
        if _is_valid_ip(candidate) and not _is_trusted_proxy(candidate):
            return candidate
    # Everything in the chain was a trusted proxy (or invalid): fall back to
    # the left-most valid entry, else the direct peer.
    for candidate in entries:
        if _is_valid_ip(candidate):
            return candidate
    return remote


def log_event(
    event,
    *,
    level="info",
    request=None,
    user=None,
    user_id=None,
    email=None,
    role=None,
    **extra,
):
    """Write a single structured security event.

    Parameters
    ----------
    event : str
        Short machine-readable event name (e.g. ``"login_failed"``).
    level : str
        One of debug/info/warning/error/critical.
    request : HttpRequest | None
        Source of ip/path/method/user_agent.
    user : User | None
        Authenticated user; auto-fills user_id/email/role when available.
    user_id, email, role
        Explicit overrides (useful for failed logins of unknown users).
    **extra
        Any additional JSON-serialisable fields.
    """
    if user is not None and getattr(user, "is_authenticated", False):
        user_id = user_id if user_id is not None else getattr(user, "pk", None)
        email = email or getattr(user, "email", None)
        role = role or getattr(user, "role", None)

    if request is not None:
        meta = getattr(request, "META", {}) or {}
        record = {
            "user_id": user_id,
            "email": email,
            "role": role,
            "ip": get_client_ip(request),
            "path": getattr(request, "path", None),
            "method": getattr(request, "method", None),
            "user_agent": (meta.get("HTTP_USER_AGENT", "") or "")[:512],
        }
    else:
        record = {
            "user_id": user_id,
            "email": email,
            "role": role,
            "ip": None,
            "path": None,
            "method": None,
            "user_agent": None,
        }

    record.update(
        {
            "timestamp": datetime.now(UTC).isoformat(),
            "event": event,
            "level": level,
        }
    )
    from django.conf import settings

    record.setdefault("app", getattr(settings, "APP_NAME", "poltektalent"))
    record.setdefault("env", getattr(settings, "ENVIRONMENT", "dev"))
    record.update(extra)

    lvl = level if level in _VALID_LEVELS else "info"
    # json.dumps escapes newlines, guaranteeing "one event == one line".
    _logger.log(
        getattr(logging, lvl.upper(), logging.INFO),
        json.dumps(record, ensure_ascii=False, default=str),
    )
    return record
