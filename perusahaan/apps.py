from django.apps import AppConfig


class PerusahaanConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "perusahaan"
    verbose_name = "Perusahaan"

    def ready(self):
        from . import signals  # noqa: F401
