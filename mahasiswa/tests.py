"""Mahasiswa profile tests: signal auto-creation, access control, editing."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.logtest import LogCaptureMixin
from lowongan.models import Lamaran, Lowongan

from .models import MahasiswaProfile

User = get_user_model()


class DashboardPaginationTests(TestCase):
    def test_student_dashboard_is_paginated(self):
        mahasiswa = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        company = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        for i in range(25):
            lowongan = Lowongan.objects.create(
                perusahaan=company.perusahaan_profile, judul=f"Magang {i:02d}", deskripsi="x"
            )
            Lamaran.objects.create(mahasiswa=mahasiswa.mahasiswa_profile, lowongan=lowongan)

        self.client.force_login(mahasiswa)
        response = self.client.get(reverse("mahasiswa:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["lamaran_list"]), 20)

        response = self.client.get(reverse("mahasiswa:dashboard"), {"page": 2})
        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(len(response.context["lamaran_list"]), 5)


class ProfileSignalTests(TestCase):
    def test_profile_auto_created_for_mahasiswa(self):
        user = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.assertTrue(MahasiswaProfile.objects.filter(user=user).exists())

    def test_profile_not_created_for_perusahaan(self):
        user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.assertFalse(MahasiswaProfile.objects.filter(user=user).exists())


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
        response = self.client.get(reverse("mahasiswa:profile"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_perusahaan_cannot_view_mahasiswa_profile(self):
        self.client.force_login(self.perusahaan)
        response = self.client.get(reverse("mahasiswa:profile"))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.events("access_denied"))

    def test_mahasiswa_can_view_own_profile(self):
        self.client.force_login(self.mahasiswa)
        response = self.client.get(reverse("mahasiswa:profile"))
        self.assertEqual(response.status_code, 200)

    def test_mahasiswa_can_edit_own_profile(self):
        self.client.force_login(self.mahasiswa)
        response = self.client.post(
            reverse("mahasiswa:profile_edit"),
            {
                "nama": "Budi Santoso",
                "nim": "12345678",
                "prodi": "Teknik Informatika",
                "semester": 5,
                "bio": "Suka keamanan siber",
                "skill": "Python, Django",
                "github_url": "https://github.com/budi",
                "linkedin_url": "https://linkedin.com/in/budi",
            },
        )
        self.assertRedirects(response, reverse("mahasiswa:profile"))
        profile = MahasiswaProfile.objects.get(user=self.mahasiswa)
        self.assertEqual(profile.nama, "Budi Santoso")
        self.assertEqual(profile.nim, "12345678")
        self.assertEqual(profile.skills_list, ["Python", "Django"])

    def test_mahasiswa_cannot_access_perusahaan_profile(self):
        self.client.force_login(self.mahasiswa)
        response = self.client.get(reverse("perusahaan:profile_edit"))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.events("access_denied"))
