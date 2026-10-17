from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Accounts (custom user, auth)"

    def ready(self):
        # Connect the authentication -> security-logging signal receivers.
        from . import signals  # noqa: F401
