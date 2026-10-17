"""Lowongan (internship vacancy) model."""
from django.db import models
from django.utils import timezone

from perusahaan.models import PerusahaanProfile


class Lowongan(models.Model):
    perusahaan = models.ForeignKey(
        PerusahaanProfile,
        on_delete=models.CASCADE,
        related_name="lowongan",
    )
    judul = models.CharField("Judul", max_length=200)
    bidang = models.CharField("Bidang", max_length=120, blank=True)
    deskripsi = models.TextField("Deskripsi")
    requirement = models.TextField("Persyaratan", blank=True)
    lokasi = models.CharField("Lokasi", max_length=150, blank=True)
    kuota = models.PositiveIntegerField("Kuota", default=1)
    deadline = models.DateField("Batas lamaran", null=True, blank=True)
    status_aktif = models.BooleanField("Aktif", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Lowongan"
        verbose_name_plural = "Lowongan"

    def __str__(self):
        return f"{self.judul} — {self.perusahaan}"

    @property
    def is_expired(self):
        return bool(self.deadline and self.deadline < timezone.localdate())

    @property
    def is_open(self):
        """Whether students may apply right now."""
        return self.status_aktif and not self.is_expired


class Lamaran(models.Model):
    """A student's application to a vacancy (unique per student + vacancy)."""

    class Status(models.TextChoices):
        DIKIRIM = "dikirim", "Dikirim"
        DIPROSES = "diproses", "Diproses"
        DITERIMA = "diterima", "Diterima"
        DITOLAK = "ditolak", "Ditolak"

    mahasiswa = models.ForeignKey(
        "mahasiswa.MahasiswaProfile",
        on_delete=models.CASCADE,
        related_name="lamaran",
    )
    lowongan = models.ForeignKey(
        Lowongan,
        on_delete=models.CASCADE,
        related_name="lamaran",
    )
    status = models.CharField(
        "Status",
        max_length=20,
        choices=Status.choices,
        default=Status.DIKIRIM,
    )
    catatan = models.TextField("Catatan pelamar", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["mahasiswa", "lowongan"],
                name="unique_lamaran_per_mahasiswa_lowongan",
            )
        ]
        verbose_name = "Lamaran"
        verbose_name_plural = "Lamaran"

    def __str__(self):
        return f"{self.mahasiswa} -> {self.lowongan}"
