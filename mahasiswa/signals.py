"""Create a MahasiswaProfile automatically when a mahasiswa user is created."""
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import MahasiswaProfile


@receiver(post_save, sender=settings.AUTH_USER_MODEL, dispatch_uid="mahasiswa.create_profile")
def create_mahasiswa_profile(sender, instance, created, **kwargs):
    if created and instance.role == "mahasiswa":
        MahasiswaProfile.objects.get_or_create(user=instance)
