"""Perusahaan data model."""
from django.conf import settings
from django.db import models


class PerusahaanProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="perusahaan_profile",
    )
    nama = models.CharField("Nama perusahaan", max_length=150, blank=True)
    bidang = models.CharField("Bidang usaha", max_length=120, blank=True)
    lokasi = models.CharField("Lokasi", max_length=150, blank=True)
    deskripsi = models.TextField("Deskripsi", blank=True)
    website = models.URLField("Website", max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profil perusahaan"
        verbose_name_plural = "Profil perusahaan"

    def __str__(self):
        return self.nama or self.user.email
