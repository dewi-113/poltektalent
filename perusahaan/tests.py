"""Perusahaan profile tests: signal auto-creation, access control, editing."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.logtest import LogCaptureMixin

from .models import PerusahaanProfile

User = get_user_model()


class ProfileSignalTests(TestCase):
    def test_profile_auto_created_for_perusahaan(self):
        user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.assertTrue(PerusahaanProfile.objects.filter(user=user).exists())

    def test_profile_not_created_for_mahasiswa(self):
        user = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.assertFalse(PerusahaanProfile.objects.filter(user=user).exists())


class ProfileAccessTests(LogCaptureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.mahasiswa = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.perusahaan = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )

    def test_profile_requires_login(self):
        response = self.client.get(reverse("perusahaan:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_mahasiswa_cannot_view_perusahaan_profile(self):
        self.client.force_login(self.mahasiswa)
        response = self.client.get(reverse("perusahaan:profile"))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.events("access_denied"))

    def test_perusahaan_can_view_own_profile(self):
        self.client.force_login(self.perusahaan)
        response = self.client.get(reverse("perusahaan:profile"))
        self.assertEqual(response.status_code, 200)

    def test_perusahaan_can_edit_own_profile(self):
        self.client.force_login(self.perusahaan)
        response = self.client.post(
            reverse("perusahaan:profile_edit"),
            {
                "nama": "PT Teknologi Nusantara",
                "bidang": "Teknologi Informasi",
                "lokasi": "Batam",
                "deskripsi": "Perusahaan teknologi.",
                "website": "https://teknusantara.example.com",
            },
        )
        self.assertRedirects(response, reverse("perusahaan:profile"))
        profile = PerusahaanProfile.objects.get(user=self.perusahaan)
        self.assertEqual(profile.nama, "PT Teknologi Nusantara")
        self.assertEqual(profile.lokasi, "Batam")

    def test_perusahaan_cannot_access_mahasiswa_profile(self):
        self.client.force_login(self.perusahaan)
        response = self.client.get(reverse("mahasiswa:profile_edit"))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.events("access_denied"))
