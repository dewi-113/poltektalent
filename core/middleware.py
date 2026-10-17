"""
Security-focused request middleware.

It emits structured JSON events for:
  * ``suspicious_request`` – common scanner / attack signatures in the URL,
  * ``access_denied``      – any 403 response (permission / IDOR attempts),
  * ``rate_limited``       – any 429 response,
  * ``server_error``       – any unhandled exception or 5xx response.

The middleware is placed AFTER ``AuthenticationMiddleware`` so ``request.user``
is populated for every event.
"""
import re

from core.security_logger import log_event

# Signatures commonly produced by automated scanners / web attacks. These are
# only used for LOGGING (they never block a request — blocking is the WAF's job).
_SUSPICIOUS_PATTERNS = [
    (r"\.\./", "path_traversal"),
    (r"(?:etc/passwd|win\.ini)", "file_inclusion"),
    (r"union\s+select", "sql_injection"),
    (r"<script", "xss"),
    (r"onerror\s*=", "xss"),
    (r"javascript:", "xss"),
    (r"\.\.%2f", "path_traversal"),
    (r"(?:wp-admin|wp-login|phpmyadmin|\.git/|/\.env|xmlrpc\.php)", "recon"),
    (r"';?\s*(?:or|and)\s+1\s*=\s*1", "sql_injection"),
    (r"\bselect\b.+\bfrom\b", "sql_injection"),
]
_COMPILED_PATTERNS = [(re.compile(p, re.IGNORECASE), name) for p, name in _SUSPICIOUS_PATTERNS]


class SecurityLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        self._log_if_suspicious(request)

        try:
            response = self.get_response(request)
        except Exception:
            log_event(
                "server_error",
                level="error",
                request=request,
                detail="unhandled_exception",
            )
            raise

        status_code = getattr(response, "status_code", 200)
        if status_code == 403:
            # ``deny()`` may have attached resource context for precise auditing.
            extra_context = getattr(request, "security_log_extra", None) or {}
            log_event(
                "access_denied",
                level="warning",
                request=request,
                status_code=status_code,
                detail="forbidden_response",
                **extra_context,
            )
        elif status_code == 429:
            # Our rate-limit decorator already logged a richer event; only log
            # here as a fallback for other 429 sources (e.g. django-axes).
            if not getattr(request, "_rate_limit_logged", False):
                extra_context = getattr(request, "security_log_extra", None) or {}
                log_event(
                    "rate_limited",
                    level="warning",
                    request=request,
                    status_code=status_code,
                    **extra_context,
                )
        elif status_code >= 500:
            log_event(
                "server_error",
                level="error",
                request=request,
                status_code=status_code,
            )
        return response

    @staticmethod
    def _log_if_suspicious(request):
        try:
            target = request.get_full_path()
        except Exception:
            target = getattr(request, "path", "") or ""

        for pattern, label in _COMPILED_PATTERNS:
            if pattern.search(target):
                log_event(
                    "suspicious_request",
                    level="warning",
                    request=request,
                    signature=label,
                    query=target[:1024],
                )
                break
