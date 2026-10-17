"""Custom user model.

Email is the login identifier (``USERNAME_FIELD``). There are exactly two web
roles: ``mahasiswa`` and ``perusahaan``. Infrastructure/SOC staff use Django's
superuser flag instead of a web role, so ``role`` may be blank for them.
"""
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager):
    """Manager for the email based :class:`User` model."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("Email wajib diisi.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser harus memiliki is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser harus memiliki is_superuser=True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    class Role(models.TextChoices):
        MAHASISWA = "mahasiswa", "Mahasiswa"
        PERUSAHAAN = "perusahaan", "Perusahaan"

    email = models.EmailField("Email", unique=True)
    role = models.CharField(
        "Peran",
        max_length=20,
        choices=Role.choices,
        blank=True,
        db_index=True,
    )
    is_active = models.BooleanField("Aktif", default=True)
    is_staff = models.BooleanField("Staf", default=False)
    date_joined = models.DateTimeField("Terdaftar", default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    class Meta:
        verbose_name = "Pengguna"
        verbose_name_plural = "Pengguna"

    def __str__(self):
        return self.email

    def save(self, *args, **kwargs):
        # Always store emails lower-cased so uniqueness checks are reliable.
        self.email = self.email.lower()
        super().save(*args, **kwargs)

    @property
    def is_mahasiswa(self):
        return self.role == self.Role.MAHASISWA

    @property
    def is_perusahaan(self):
        return self.role == self.Role.PERUSAHAAN
