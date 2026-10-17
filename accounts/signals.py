"""Authentication-related signals -> centralised security logging.

Instead of scattering ``log_event`` calls across views, we hook Django's built
in authentication signals plus django-axes' ``user_locked_out`` signal:

    user_logged_in   -> login_success
    user_login_failed-> login_failed
    user_logged_out  -> logout
    user_locked_out  -> account_locked   (django-axes)

``register_success`` and ``password_changed`` are logged directly in their
views because no reliable built-in signal exists for them.
"""
from axes.signals import user_locked_out
from django.contrib.auth.signals import (
    user_logged_in,
    user_logged_out,
    user_login_failed,
)
from django.dispatch import receiver

from core.security_logger import log_event


@receiver(user_logged_in, dispatch_uid="accounts.log_login_success")
def log_login_success(sender, request, user, **kwargs):
    log_event("login_success", request=request, user=user)


@receiver(user_logged_out, dispatch_uid="accounts.log_logout")
def log_logout(sender, request, user, **kwargs):
    # ``user`` can be None when an anonymous session is flushed.
    log_event("logout", request=request, user=user)


@receiver(user_login_failed, dispatch_uid="accounts.log_login_failed")
def log_login_failed(sender, credentials, request=None, **kwargs):
    credentials = credentials or {}
    email = credentials.get("username") or credentials.get("email")
    log_event(
        "login_failed",
        level="warning",
        request=request,
        email=email,
        reason="bad_credentials",
    )


@receiver(user_locked_out, dispatch_uid="accounts.log_account_locked")
def log_account_locked(sender, request, username, ip_address, **kwargs):
    log_event(
        "account_locked",
        level="warning",
        request=request,
        email=username,
        ip=ip_address,
        reason="too_many_failed_attempts",
    )
