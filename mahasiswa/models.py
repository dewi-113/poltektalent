"""Mahasiswa data model."""
import uuid

from django.conf import settings
from django.core.validators import FileExtensionValidator
from django.db import models


def cv_upload_to(instance, filename):
    """Deterministic, non-guessable private path for an uploaded CV.

    The original filename is discarded and replaced with a random UUID so that
    CVs cannot be enumerated or predicted via URL guessing. (Validation of the
    PDF content happens in the upload view, Stage 6.)
    """
    ext = "pdf"
    if "." in filename:
        ext = filename.rsplit(".", 1)[-1].lower()
    return f"cv/{uuid.uuid4().hex}.{ext}"


class MahasiswaProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="mahasiswa_profile",
    )
    nama = models.CharField("Nama lengkap", max_length=150, blank=True)
    nim = models.CharField("NIM", max_length=30, blank=True)
    prodi = models.CharField("Program studi", max_length=120, blank=True)
    semester = models.PositiveSmallIntegerField("Semester", null=True, blank=True)
    bio = models.TextField("Bio singkat", blank=True)
    skill = models.TextField("Skill", blank=True, help_text="Pisahkan dengan koma")
    github_url = models.URLField("GitHub", max_length=200, blank=True)
    linkedin_url = models.URLField("LinkedIn", max_length=200, blank=True)
    cv_file = models.FileField(
        "CV (PDF)",
        upload_to=cv_upload_to,
        max_length=255,
        blank=True,
        null=True,
        validators=[FileExtensionValidator(allowed_extensions=["pdf"])],
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Profil mahasiswa"
        verbose_name_plural = "Profil mahasiswa"

    def __str__(self):
        return self.nama or self.user.email

    @property
    def skills_list(self):
        return [s.strip() for s in self.skill.split(",") if s.strip()]
