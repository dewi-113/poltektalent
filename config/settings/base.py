"""
Base settings shared by every environment (Poltektalent).

Rules:
  * Every sensitive value is read from an environment variable (see .env.example).
  * Nothing secret is ever hardcoded here.
  * Environment specific overrides live in dev.py / prod.py.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

# ---------------------------------------------------------------------------
# Paths & .env loading
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# load_dotenv does NOT override already-exported environment variables, so in
# production real env vars always win over the .env file.
load_dotenv(BASE_DIR / ".env")


# ---------------------------------------------------------------------------
# Small typed env helpers (fail closed on bad values)
# ---------------------------------------------------------------------------
def env(key, default=None):
    return os.environ.get(key, default)


def env_bool(key, default=False):
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_int(key, default=0):
    try:
        return int(os.environ.get(key, default))
    except (TypeError, ValueError):
        return default


def env_list(key, default=None):
    raw = os.environ.get(key)
    if not raw:
        return list(default or [])
    return [item.strip() for item in raw.split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Core
# ---------------------------------------------------------------------------
SECRET_KEY = env("DJANGO_SECRET_KEY")
DEBUG = env_bool("DJANGO_DEBUG", False)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", ["localhost", "127.0.0.1"])
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

# Django admin must never live on the default "/admin/" path.
_admin_path = env("DJANGO_ADMIN_PATH", "panel-secure").strip().strip("/")
ADMIN_URL = (_admin_path or "panel-secure") + "/"

# Whether we sit behind a trusted reverse proxy / WAF (affects X-Forwarded-*).
TRUST_PROXY_HEADERS = env_bool("TRUST_PROXY_HEADERS", False)

# Comma separated list of CIDRs of proxies whose forwarding headers we trust.
# Forwarded client-IP headers (CF-Connecting-IP / X-Forwarded-For) are ONLY
# honoured when the direct peer (REMOTE_ADDR) belongs to one of these networks.
TRUSTED_PROXIES = env_list("TRUSTED_PROXIES")

# Identity stamps written into every structured JSON log line so Wazuh can
# filter records per application / environment.
APP_NAME = env("APP_NAME", "poltektalent")

# ---------------------------------------------------------------------------
# Applications
# ---------------------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.sitemaps",
    # Third-party
    "axes",
    "django_prometheus",
    # Local apps
    "core",
    "accounts",
    "mahasiswa",
    "perusahaan",
    "lowongan",
]

MIDDLEWARE = [
    # django-prometheus timing middleware must wrap everything else.
    "django_prometheus.middleware.PrometheusBeforeMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    # Custom structured security logging (denied access, suspicious requests,
    # unhandled errors). Must run after auth so request.user is available.
    "core.middleware.SecurityLogMiddleware",
    # Prometheus response/metrics middleware (paired with the "before" one).
    "django_prometheus.middleware.PrometheusAfterMiddleware",
    # django-axes must be the LAST middleware (it inspects request.axes_locked_out).
    "axes.middleware.AxesMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# ---------------------------------------------------------------------------
# Database (MySQL 8 in production; SQLite fallback for local development)
# ---------------------------------------------------------------------------
DB_ENGINE = env("DB_ENGINE", "sqlite").strip().lower()

if DB_ENGINE in {"mysql", "django.db.backends.mysql"}:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": env("DB_NAME", "poltektalent"),
            "USER": env("DB_USER", "poltektalent"),
            "PASSWORD": env("DB_PASSWORD", ""),
            "HOST": env("DB_HOST", "db"),
            "PORT": env("DB_PORT", "3306"),
            "OPTIONS": {
                "charset": "utf8mb4",
                "init_command": "SET sql_mode='STRICT_TRANS_TABLES'",
            },
            "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
        }
    }
else:
    # Local development / tests only.
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": env("DB_NAME", str(BASE_DIR / "db.sqlite3")),
        }
    }

# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"

# AxesStandaloneBackend first so lockouts are enforced, then Django's backend.
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

LOGIN_URL = "accounts:login"
LOGIN_REDIRECT_URL = "accounts:dashboard_redirect"
LOGOUT_REDIRECT_URL = "index"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
     "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2SHA1PasswordHasher",
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
]

# ---------------------------------------------------------------------------
# Brute-force protection (django-axes)
# ---------------------------------------------------------------------------
AXES_ENABLED = env_bool("AXES_ENABLED", True)
# Quiet the axes startup banner unless explicitly requested.
AXES_VERBOSE = env_bool("AXES_VERBOSE", False)
# Lock out after N failed attempts within the cool-off window.
AXES_FAILURE_LIMIT = env_int("AXES_FAILURE_LIMIT", 5)
# Cool-off window in hours (float accepted by axes, e.g. "0.5" == 30 minutes).
AXES_COOLOFF_TIME = float(env("AXES_COOLOFF_TIME_HOURS", "1"))
# Lock out by BOTH the targeted account and the source IP (independently).
AXES_LOCKOUT_PARAMETERS = ["username", "ip_address"]
# Our login form posts the identifier under the "username" key (Django's
# convention for AuthenticationForm), so tell axes where to read it from.
AXES_USERNAME_FORM_FIELD = "username"
# A successful login clears the failure counter for that identity.
AXES_RESET_ON_SUCCESS = True
# Return HTTP 429 Too Many Requests on lockout instead of the default 403.
AXES_HTTP_RESPONSE_CODE = env_int("AXES_HTTP_RESPONSE_CODE", 429)
# Reuse our proxy-aware IP resolver so axes sees the same client IP we log.
AXES_CLIENT_IP_CALLABLE = "core.security_logger.get_client_ip"
# Friendly lockout page.
AXES_LOCKOUT_TEMPLATE = "accounts/locked_out.html"

# ---------------------------------------------------------------------------
# Internationalisation
# ---------------------------------------------------------------------------
LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Static files (public) and private media (served only through authorised views)
# ---------------------------------------------------------------------------
STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").exists() else []

# Private uploads (CVs) live OUTSIDE the static directory and are never served
# directly by the web server; access goes through permission-checked views.
PRIVATE_MEDIA_ROOT = Path(env("PRIVATE_MEDIA_ROOT", str(BASE_DIR / "media" / "private")))
# FileField destinations resolve here. MEDIA_URL is intentionally NOT set to a
# public route — there is no /media/ URL pattern, so nothing is served directly.
MEDIA_ROOT = PRIVATE_MEDIA_ROOT
CV_UPLOAD_DIR = "cv"
CV_MAX_BYTES = env_int("CV_MAX_BYTES", 2 * 1024 * 1024)  # 2 MB
# Declared content types we accept for a CV (the magic-byte check is the
# authoritative one; this only rejects obviously wrong client declarations).
CV_ALLOWED_CONTENT_TYPES = {"application/pdf", "application/x-pdf"}

# Uploaded files are private: owner read/write only (0600), never world-readable.
FILE_UPLOAD_PERMISSIONS = 0o600
# Cap in-memory uploads; larger files stream to a temporary file. Kept modest so
# a single request cannot exhaust memory (the per-file CV limit is separate).
FILE_UPLOAD_MAX_MEMORY_SIZE = env_int(
    "FILE_UPLOAD_MAX_MEMORY_SIZE", 5 * 1024 * 1024
)
DATA_UPLOAD_MAX_MEMORY_SIZE = env_int(
    "DATA_UPLOAD_MAX_MEMORY_SIZE", 5 * 1024 * 1024
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Security headers & cookies (safe defaults; prod.py tightens further)
# ---------------------------------------------------------------------------
SECURE_CONTENT_TYPE_NOSNIFF = True          # X-Content-Type-Options: nosniff
SECURE_REFERRER_POLICY = "same-origin"      # Referrer-Policy
X_FRAME_OPTIONS = "DENY"                     # X-Frame-Options: DENY

SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"

# TLS related settings are environment controlled (enabled in production).
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", False)
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", False)
SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("SECURE_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("SECURE_HSTS_PRELOAD", False)

if TRUST_PROXY_HEADERS:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ---------------------------------------------------------------------------
# Observability (Prometheus metrics at /metrics)
# ---------------------------------------------------------------------------
# When non-empty, /metrics requires either an "Authorization: Bearer <token>"
# header or a "?token=<token>" query parameter. Leave empty to expose metrics
# unauthenticated (only sensible on a trusted internal network).
METRICS_TOKEN = env("METRICS_TOKEN", "")

# ---------------------------------------------------------------------------
# Application-level rate limiting (cache backed; non-login endpoints only)
# ---------------------------------------------------------------------------
# Each endpoint maps scopes ("ip" and/or "user") to a "count/window_seconds"
# budget, e.g. "5/3600" == 5 requests per hour. Every value is env-overridable
# so operators can tune (or disable) limits without a code change.
RATE_LIMIT_ENABLED = env_bool("RATE_LIMIT_ENABLED", True)
RATE_LIMITS = {
    # Anonymous, so keyed by IP only.
    "register": {
        "ip": env("RATE_LIMIT_REGISTER_IP", "5/3600"),
    },
    "lamar": {
        "user": env("RATE_LIMIT_LAMAR_USER", "30/3600"),
        "ip": env("RATE_LIMIT_LAMAR_IP", "60/3600"),
    },
    "cv_upload": {
        "user": env("RATE_LIMIT_CV_UPLOAD_USER", "10/3600"),
        "ip": env("RATE_LIMIT_CV_UPLOAD_IP", "30/3600"),
    },
    "password_change": {
        "user": env("RATE_LIMIT_PASSWORD_CHANGE_USER", "5/3600"),
        "ip": env("RATE_LIMIT_PASSWORD_CHANGE_IP", "20/3600"),
    },
}

# ---------------------------------------------------------------------------
# Structured logging (one JSON event per line -> easy to ship to Wazuh)
# ---------------------------------------------------------------------------
LOG_DIR = Path(env("LOG_DIR", "/var/log/poltektalent"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    # Fall back to a local directory if the configured path is not writable
    # (e.g. running the dev server without root privileges).
    LOG_DIR = BASE_DIR / "logs"
    LOG_DIR.mkdir(parents=True, exist_ok=True)

SECURITY_LOG_FILE = Path(env("SECURITY_LOG_FILE", str(LOG_DIR / "app.log")))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "json": {"format": "%(message)s"},
        "verbose": {
            "format": "[{asctime}] {levelname} {name} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
        },
        # RotatingFileHandler works cross-platform and keeps logs bounded.
        "security_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(SECURITY_LOG_FILE),
            "maxBytes": env_int("SECURITY_LOG_MAX_BYTES", 10 * 1024 * 1024),
            "backupCount": env_int("SECURITY_LOG_BACKUP_COUNT", 5),
            "encoding": "utf-8",
            "formatter": "json",
        },
        "app_file": {
            "class": "logging.handlers.RotatingFileHandler",
            "filename": str(LOG_DIR / "django.log"),
            "maxBytes": env_int("SECURITY_LOG_MAX_BYTES", 10 * 1024 * 1024),
            "backupCount": env_int("SECURITY_LOG_BACKUP_COUNT", 5),
            "encoding": "utf-8",
            "formatter": "verbose",
        },
    },
    "loggers": {
        # Dedicated structured security logger: writes JSON to file AND stdout.
        "poltektalent.security": {
            "handlers": ["security_file", "console"],
            "level": env("SECURITY_LOG_LEVEL", "INFO"),
            "propagate": False,
        },
        "django": {
            "handlers": ["app_file", "console"],
            "level": "INFO",
            "propagate": False,
        },
        "django.request": {
            "handlers": ["app_file"],
            "level": "WARNING",
            "propagate": False,
        },
        # Keep axes warnings (lockouts) but hide its chatty INFO bookkeeping;
        # our own structured events are the source of truth for the SIEM.
        "axes": {
            "handlers": ["console"],
            "level": "WARNING",
            "propagate": False,
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
}
