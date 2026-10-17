"""Lamaran (application) tests: submission rules, dashboards and anti-IDOR."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.logtest import LogCaptureMixin

from .models import Lamaran, Lowongan

User = get_user_model()


class LamaranFlowTests(LogCaptureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.company_user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.company = self.company_user.perusahaan_profile
        self.other_user = User.objects.create_user(
            "hr2@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.other_company = self.other_user.perusahaan_profile

        self.mahasiswa_user = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.mahasiswa = self.mahasiswa_user.mahasiswa_profile

        self.other_mahasiswa_user = User.objects.create_user(
            "mhs2@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.other_mahasiswa = self.other_mahasiswa_user.mahasiswa_profile

        self.open_lowongan = Lowongan.objects.create(
            perusahaan=self.company, judul="Magang Terbuka", deskripsi="x", status_aktif=True
        )
        self.closed_lowongan = Lowongan.objects.create(
            perusahaan=self.company, judul="Magang Tutup", deskripsi="x", status_aktif=False
        )
        self.expired_lowongan = Lowongan.objects.create(
            perusahaan=self.company,
            judul="Magang Kedaluwarsa",
            deskripsi="x",
            status_aktif=True,
            deadline=timezone.localdate() - timedelta(days=1),
        )

    # --- apply -------------------------------------------------------------
    def test_mahasiswa_can_apply_and_event_logged(self):
        self.client.force_login(self.mahasiswa_user)
        response = self.client.post(reverse("lowongan:apply", args=[self.open_lowongan.pk]))
        self.assertRedirects(response, reverse("mahasiswa:dashboard"))
        self.assertTrue(
            Lamaran.objects.filter(mahasiswa=self.mahasiswa, lowongan=self.open_lowongan).exists()
        )
        self.assertEqual(len(self.events("lamaran_submitted")), 1)

    def test_duplicate_apply_is_ignored(self):
        Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=self.open_lowongan)
        self.client.force_login(self.mahasiswa_user)
        response = self.client.post(reverse("lowongan:apply", args=[self.open_lowongan.pk]))
        self.assertRedirects(response, reverse("lowongan:detail", args=[self.open_lowongan.pk]))
        self.assertEqual(
            Lamaran.objects.filter(mahasiswa=self.mahasiswa, lowongan=self.open_lowongan).count(),
            1,
        )

    def test_cannot_apply_to_closed_lowongan(self):
        self.client.force_login(self.mahasiswa_user)
        self.client.post(reverse("lowongan:apply", args=[self.closed_lowongan.pk]))
        self.assertFalse(
            Lamaran.objects.filter(mahasiswa=self.mahasiswa, lowongan=self.closed_lowongan).exists()
        )

    def test_cannot_apply_to_expired_lowongan(self):
        self.client.force_login(self.mahasiswa_user)
        self.client.post(reverse("lowongan:apply", args=[self.expired_lowongan.pk]))
        self.assertFalse(
            Lamaran.objects.filter(mahasiswa=self.mahasiswa, lowongan=self.expired_lowongan).exists()
        )

    def test_perusahaan_cannot_apply(self):
        self.client.force_login(self.company_user)
        response = self.client.post(reverse("lowongan:apply", args=[self.open_lowongan.pk]))
        self.assertEqual(response.status_code, 403)

    # --- perusahaan viewing applicants -------------------------------------
    def test_company_lists_only_own_vacancy_applicants(self):
        Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=self.open_lowongan)
        self.client.force_login(self.company_user)
        response = self.client.get(reverse("lowongan:pelamar_list", args=[self.open_lowongan.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.mahasiswa.user.email)

    def test_company_cannot_list_other_company_applicants(self):
        foreign = Lowongan.objects.create(
            perusahaan=self.other_company, judul="Milik Lain", deskripsi="x"
        )
        self.client.force_login(self.company_user)
        response = self.client.get(reverse("lowongan:pelamar_list", args=[foreign.pk]))
        self.assertEqual(response.status_code, 403)
        denied = self.events("access_denied")
        self.assertTrue(denied)
        self.assertEqual(denied[0]["resource"], "lowongan")

    def test_company_cannot_view_pelamar_detail_of_other_company(self):
        foreign = Lowongan.objects.create(
            perusahaan=self.other_company, judul="Milik Lain", deskripsi="x"
        )
        foreign_lamaran = Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=foreign)
        self.client.force_login(self.company_user)
        response = self.client.get(reverse("lowongan:pelamar_detail", args=[foreign_lamaran.pk]))
        self.assertEqual(response.status_code, 403)
        denied = self.events("access_denied")
        self.assertTrue(denied)
        self.assertEqual(denied[0]["resource"], "lamaran")
        self.assertEqual(denied[0]["resource_id"], foreign_lamaran.pk)

    def test_company_can_view_own_pelamar_detail(self):
        lamaran = Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=self.open_lowongan)
        self.client.force_login(self.company_user)
        response = self.client.get(reverse("lowongan:pelamar_detail", args=[lamaran.pk]))
        self.assertEqual(response.status_code, 200)

    # --- status update -----------------------------------------------------
    def test_company_updates_status_and_event_logged(self):
        lamaran = Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=self.open_lowongan)
        self.client.force_login(self.company_user)
        response = self.client.post(
            reverse("lowongan:lamaran_status", args=[lamaran.pk]),
            {"status": "diterima"},
        )
        self.assertRedirects(response, reverse("lowongan:pelamar_detail", args=[lamaran.pk]))
        lamaran.refresh_from_db()
        self.assertEqual(lamaran.status, "diterima")
        changed = self.events("lamaran_status_changed")
        self.assertEqual(len(changed), 1)
        self.assertEqual(changed[0]["previous_status"], "dikirim")
        self.assertEqual(changed[0]["new_status"], "diterima")

    def test_company_cannot_update_other_company_status(self):
        foreign = Lowongan.objects.create(
            perusahaan=self.other_company, judul="Milik Lain", deskripsi="x"
        )
        foreign_lamaran = Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=foreign)
        self.client.force_login(self.company_user)
        response = self.client.post(
            reverse("lowongan:lamaran_status", args=[foreign_lamaran.pk]),
            {"status": "diterima"},
        )
        self.assertEqual(response.status_code, 403)
        foreign_lamaran.refresh_from_db()
        self.assertEqual(foreign_lamaran.status, "dikirim")

    # --- dashboards --------------------------------------------------------
    def test_mahasiswa_dashboard_shows_only_own_lamaran(self):
        Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=self.open_lowongan)
        Lamaran.objects.create(mahasiswa=self.other_mahasiswa, lowongan=self.open_lowongan)
        self.client.force_login(self.mahasiswa_user)
        response = self.client.get(reverse("mahasiswa:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["lamaran_list"]), 1)

    def test_mahasiswa_cannot_open_company_dashboard(self):
        self.client.force_login(self.mahasiswa_user)
        response = self.client.get(reverse("perusahaan:dashboard"))
        self.assertEqual(response.status_code, 403)

    def test_company_dashboard_counts_only_own(self):
        Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=self.open_lowongan)
        foreign = Lowongan.objects.create(
            perusahaan=self.other_company, judul="Milik Lain", deskripsi="x"
        )
        Lamaran.objects.create(mahasiswa=self.mahasiswa, lowongan=foreign)
        self.client.force_login(self.company_user)
        response = self.client.get(reverse("perusahaan:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["stats"]["total_pelamar"], 1)

    # --- post-login routing ------------------------------------------------
    def test_login_redirects_to_dashboard_router(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "mhs@example.com", "password": "SangatRahasia2026!"},
        )
        self.assertRedirects(
            response,
            reverse("accounts:dashboard_redirect"),
            fetch_redirect_response=False,
        )

    def test_dashboard_router_sends_mahasiswa_to_dashboard(self):
        self.client.force_login(self.mahasiswa_user)
        response = self.client.get(reverse("accounts:dashboard_redirect"))
        self.assertRedirects(response, reverse("mahasiswa:dashboard"))

    def test_dashboard_router_sends_company_to_dashboard(self):
        self.client.force_login(self.company_user)
        response = self.client.get(reverse("accounts:dashboard_redirect"))
        self.assertRedirects(response, reverse("perusahaan:dashboard"))
