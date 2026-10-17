"""Lowongan tests: public search/filter, CRUD and IDOR/ownership protection."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from core.logtest import LogCaptureMixin

from .models import Lamaran, Lowongan

User = get_user_model()


class PaginationTests(TestCase):
    """20 items per page on the public list, management list and pelamar list."""

    def setUp(self):
        self.company_user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.company = self.company_user.perusahaan_profile
        self.company.nama = "PT Contoh"
        self.company.save()

        # 25 active + 25 inactive vacancies => only the active ones paginate.
        for i in range(25):
            Lowongan.objects.create(
                perusahaan=self.company,
                judul=f"Lowongan Aktif {i:02d}",
                bidang="Teknologi",
                lokasi="Batam",
                deskripsi="Deskripsi lowongan uji.",
                status_aktif=True,
            )
        for i in range(25):
            Lowongan.objects.create(
                perusahaan=self.company,
                judul=f"Lowongan Tutup {i:02d}",
                deskripsi="x",
                status_aktif=False,
            )

    def test_public_list_first_page_has_20_items(self):
        response = self.client.get(reverse("lowongan:list"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["lowongan_list"]), 20)
        self.assertEqual(response.context["page_obj"].number, 1)

    def test_public_list_second_page_and_filters_retained(self):
        response = self.client.get(
            reverse("lowongan:list"), {"page": 2, "q": "Aktif", "bidang": "Teknologi", "lokasi": "Batam"}
        )
        self.assertEqual(response.status_code, 200)
        page_obj = response.context["page_obj"]
        self.assertEqual(page_obj.number, 2)
        # Only active items are in the queryset (25 total -> 5 on page 2).
        self.assertEqual(len(response.context["lowongan_list"]), 5)
        querystring = response.context["querystring"]
        self.assertIn("q=Aktif", querystring)
        self.assertIn("bidang=Teknologi", querystring)
        self.assertIn("lokasi=Batam", querystring)
        self.assertNotIn("page=", querystring)

    def test_public_list_invalid_page_does_not_error(self):
        for page in ("abc", "-1", "0", "99999", ""):
            response = self.client.get(reverse("lowongan:list"), {"page": page})
            self.assertEqual(response.status_code, 200, msg=f"page={page!r}")

    def test_management_list_is_paginated(self):
        self.client.force_login(self.company_user)
        response = self.client.get(reverse("lowongan:mine"), {"page": 2})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(len(response.context["lowongan_list"]), 20)

    def test_pelamar_list_is_paginated(self):
        lowongan = Lowongan.objects.filter(
            perusahaan=self.company, status_aktif=True
        ).first()
        for i in range(25):
            student = User.objects.create_user(
                f"mhs{i}@example.com", "SangatRahasia2026!", role="mahasiswa"
            )
            Lamaran.objects.create(mahasiswa=student.mahasiswa_profile, lowongan=lowongan)

        self.client.force_login(self.company_user)
        response = self.client.get(
            reverse("lowongan:pelamar_list", args=[lowongan.pk]), {"page": 2}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["page_obj"].number, 2)
        self.assertEqual(len(response.context["lamaran_list"]), 5)


class PublicListingTests(TestCase):
    def setUp(self):
        self.company_user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.company = self.company_user.perusahaan_profile
        self.company.nama = "PT Teknologi Nusantara"
        self.company.save()

        self.active = Lowongan.objects.create(
            perusahaan=self.company,
            judul="Magang Backend Django",
            bidang="Teknologi",
            lokasi="Batam",
            deskripsi="Belajar membuat API.",
            status_aktif=True,
        )
        self.inactive = Lowongan.objects.create(
            perusahaan=self.company,
            judul="Magang Pemasaran",
            bidang="Bisnis",
            lokasi="Jakarta",
            deskripsi="Strategi pemasaran digital.",
            status_aktif=False,
        )

    def test_public_list_accessible_without_login(self):
        response = self.client.get(reverse("lowongan:list"))
        self.assertEqual(response.status_code, 200)

    def test_list_only_shows_active(self):
        response = self.client.get(reverse("lowongan:list"))
        self.assertContains(response, "Magang Backend Django")
        self.assertNotContains(response, "Magang Pemasaran")

    def test_search_by_keyword(self):
        response = self.client.get(reverse("lowongan:list"), {"q": "Backend"})
        self.assertContains(response, "Magang Backend Django")

    def test_filter_by_bidang(self):
        response = self.client.get(reverse("lowongan:list"), {"bidang": "Teknologi"})
        self.assertContains(response, "Magang Backend Django")

    def test_filter_by_lokasi(self):
        response = self.client.get(reverse("lowongan:list"), {"lokasi": "Batam"})
        self.assertContains(response, "Magang Backend Django")

    def test_public_detail_active(self):
        response = self.client.get(reverse("lowongan:detail", args=[self.active.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Magang Backend Django")

    def test_public_detail_inactive_is_404(self):
        response = self.client.get(reverse("lowongan:detail", args=[self.inactive.pk]))
        self.assertEqual(response.status_code, 404)


class LowonganCrudTests(LogCaptureMixin, TestCase):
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

        self.mahasiswa = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )

        self.own = Lowongan.objects.create(
            perusahaan=self.company, judul="Milik Sendiri", deskripsi="x"
        )
        self.foreign = Lowongan.objects.create(
            perusahaan=self.other_company, judul="Milik Orang Lain", deskripsi="x"
        )

    def _payload(self, **overrides):
        data = {
            "judul": "Magang Baru",
            "bidang": "Teknologi",
            "deskripsi": "Deskripsi lowongan.",
            "requirement": "Mahasiswa aktif",
            "lokasi": "Batam",
            "kuota": 3,
            "deadline": (timezone.localdate() + timedelta(days=30)).isoformat(),
            "status_aktif": "on",
        }
        data.update(overrides)
        return data

    def test_mahasiswa_cannot_access_management(self):
        self.client.force_login(self.mahasiswa)
        response = self.client.get(reverse("lowongan:mine"))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(self.events("access_denied"))

    def test_anonymous_redirected_from_management(self):
        response = self.client.get(reverse("lowongan:mine"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_create_lowongan_logs_event(self):
        self.client.force_login(self.company_user)
        response = self.client.post(reverse("lowongan:create"), self._payload())
        self.assertRedirects(response, reverse("lowongan:mine"))
        lowongan = Lowongan.objects.get(judul="Magang Baru")
        self.assertEqual(lowongan.perusahaan, self.company)
        self.assertEqual(len(self.events("lowongan_created")), 1)

    def test_update_own_lowongan_logs_event(self):
        self.client.force_login(self.company_user)
        response = self.client.post(
            reverse("lowongan:update", args=[self.own.pk]),
            self._payload(judul="Judul Diubah"),
        )
        self.assertRedirects(response, reverse("lowongan:mine"))
        self.own.refresh_from_db()
        self.assertEqual(self.own.judul, "Judul Diubah")
        self.assertEqual(len(self.events("lowongan_updated")), 1)

    def test_cannot_update_other_company_lowongan(self):
        self.client.force_login(self.company_user)
        response = self.client.post(
            reverse("lowongan:update", args=[self.foreign.pk]),
            self._payload(judul="Coba Curi"),
        )
        self.assertEqual(response.status_code, 403)
        denied = self.events("access_denied")
        self.assertTrue(denied)
        self.assertEqual(denied[0]["resource"], "lowongan")
        self.assertEqual(denied[0]["resource_id"], self.foreign.pk)
        self.foreign.refresh_from_db()
        self.assertEqual(self.foreign.judul, "Milik Orang Lain")

    def test_cannot_delete_other_company_lowongan(self):
        self.client.force_login(self.company_user)
        response = self.client.post(reverse("lowongan:delete", args=[self.foreign.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Lowongan.objects.filter(pk=self.foreign.pk).exists())

    def test_delete_own_lowongan_logs_event(self):
        self.client.force_login(self.company_user)
        response = self.client.post(reverse("lowongan:delete", args=[self.own.pk]))
        self.assertRedirects(response, reverse("lowongan:mine"))
        self.assertFalse(Lowongan.objects.filter(pk=self.own.pk).exists())
        self.assertEqual(len(self.events("lowongan_deleted")), 1)


class SortAndFilterTests(TestCase):
    def setUp(self):
        self.company_user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.company = self.company_user.perusahaan_profile
        today = timezone.localdate()
        self.soon = Lowongan.objects.create(
            perusahaan=self.company,
            judul="Deadline Cepat",
            deskripsi="x",
            kuota=1,
            deadline=today + timedelta(days=3),
        )
        self.later = Lowongan.objects.create(
            perusahaan=self.company,
            judul="Deadline Lama",
            deskripsi="x",
            kuota=9,
            deadline=today + timedelta(days=30),
        )
        self.expired = Lowongan.objects.create(
            perusahaan=self.company,
            judul="Sudah Lewat",
            deskripsi="x",
            kuota=5,
            deadline=today - timedelta(days=1),
        )

    def _titles(self, response):
        return [item.judul for item in response.context["lowongan_list"]]

    def test_sort_by_deadline_earliest_first(self):
        response = self.client.get(reverse("lowongan:list"), {"urutkan": "deadline"})
        self.assertEqual(self._titles(response), ["Sudah Lewat", "Deadline Cepat", "Deadline Lama"])

    def test_sort_by_kuota_desc(self):
        response = self.client.get(reverse("lowongan:list"), {"urutkan": "kuota"})
        self.assertEqual(self._titles(response)[0], "Deadline Lama")

    def test_sort_with_null_deadline_goes_last(self):
        Lowongan.objects.create(
            perusahaan=self.company, judul="Tanpa Deadline", deskripsi="x", kuota=2
        )
        response = self.client.get(reverse("lowongan:list"), {"urutkan": "deadline"})
        self.assertEqual(self._titles(response)[-1], "Tanpa Deadline")

    def test_tersedia_hides_expired(self):
        response = self.client.get(reverse("lowongan:list"), {"tersedia": "1"})
        titles = self._titles(response)
        self.assertNotIn("Sudah Lewat", titles)
        self.assertIn("Deadline Cepat", titles)

    def test_unknown_sort_value_falls_back_without_error(self):
        response = self.client.get(reverse("lowongan:list"), {"urutkan": "hack'--"})
        self.assertEqual(response.status_code, 200)
