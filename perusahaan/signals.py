"""Create a PerusahaanProfile automatically when a perusahaan user is created."""
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import PerusahaanProfile


@receiver(post_save, sender=settings.AUTH_USER_MODEL, dispatch_uid="perusahaan.create_profile")
def create_perusahaan_profile(sender, instance, created, **kwargs):
    if created and instance.role == "perusahaan":
        PerusahaanProfile.objects.get_or_create(user=instance)
