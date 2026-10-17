"""Development settings.

Convenience over safety: DEBUG on, permissive hosts, SQLite by default.
Never use this module in production (use config.settings.prod).
"""
from .base import *  # noqa: F401,F403
from .base import BASE_DIR, SECRET_KEY, env, env_bool, env_list

DEBUG = True

# Stamp every JSON log line with the environment name (dev/staging/prod).
ENVIRONMENT = env("ENVIRONMENT", "dev")

# Allow a throwaway key locally so developers can start without a .env file.
if not SECRET_KEY:
    SECRET_KEY = "dev-insecure-key-do-not-use-in-production-please-set-DJANGO_SECRET_KEY"

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", ["*"])

# Local log directory keeps the source tree self-contained.
LOG_DIR = BASE_DIR / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOGGING["handlers"]["security_file"]["filename"] = str(LOG_DIR / "app.log")  # noqa: F405
LOGGING["handlers"]["app_file"]["filename"] = str(LOG_DIR / "django.log")  # noqa: F405

# TLS/cookie security stays off locally unless explicitly turned on.
SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", False)
CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", False)
