"""Tests for the cache-backed application rate limiter.

The full ``RATE_LIMITS`` mapping is replaced per test via ``override_settings``
so each endpoint is exercised with a tiny, deterministic budget.
"""
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from core.logtest import LogCaptureMixin
from lowongan.models import Lamaran, Lowongan

User = get_user_model()

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


class RateLimitTestMixin(LogCaptureMixin):
    def setUp(self):
        super().setUp()
        cache.clear()

    def tearDown(self):
        cache.clear()
        super().tearDown()


@override_settings(
    RATE_LIMIT_ENABLED=True, RATE_LIMITS={"register": {"ip": "2/3600"}}
)
class RegisterRateLimitTests(RateLimitTestMixin, TestCase):
    def _post(self, email):
        return self.client.post(
            reverse("accounts:register"),
            {
                "email": email,
                "role": "mahasiswa",
                "password1": "SangatRahasia2026!",
                "password2": "SangatRahasia2026!",
            },
        )

    def test_third_registration_is_rate_limited(self):
        self.assertEqual(self._post("a@example.com").status_code, 302)
        self.assertEqual(self._post("b@example.com").status_code, 302)
        response = self._post("c@example.com")
        self.assertEqual(response.status_code, 429)
        self.assertFalse(User.objects.filter(email="c@example.com").exists())

        events = self.events("rate_limited")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["endpoint"], "register")
        self.assertEqual(events[0]["scope"], "ip")
        self.assertEqual(events[0]["ip"], "127.0.0.1")


@override_settings(
    RATE_LIMIT_ENABLED=False, RATE_LIMITS={"register": {"ip": "1/3600"}}
)
class RateLimitDisabledTests(RateLimitTestMixin, TestCase):
    def test_disabled_limiter_never_blocks(self):
        for i in range(3):
            response = self.client.post(
                reverse("accounts:register"),
                {
                    "email": f"user{i}@example.com",
                    "role": "mahasiswa",
                    "password1": "SangatRahasia2026!",
                    "password2": "SangatRahasia2026!",
                },
            )
            self.assertEqual(response.status_code, 302)


@override_settings(
    RATE_LIMIT_ENABLED=True, RATE_LIMITS={"password_change": {"user": "2/3600"}}
)
class PasswordChangeRateLimitTests(RateLimitTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            "ganti@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.client.force_login(self.user)

    def _post(self):
        return self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": "salah-sekali",
                "new_password1": "KataSandiBaru2026!",
                "new_password2": "KataSandiBaru2026!",
            },
        )

    def test_password_change_is_rate_limited_per_user(self):
        self.assertEqual(self._post().status_code, 200)
        self.assertEqual(self._post().status_code, 200)
        self.assertEqual(self._post().status_code, 429)

        events = self.events("rate_limited")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["endpoint"], "password_change")
        self.assertEqual(events[0]["scope"], "user")
        self.assertEqual(events[0]["user_id"], self.user.pk)


@override_settings(
    RATE_LIMIT_ENABLED=True, RATE_LIMITS={"lamar": {"user": "2/3600"}}
)
class LamarRateLimitTests(RateLimitTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.mahasiswa = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        company = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.lowongan = Lowongan.objects.create(
            perusahaan=company.perusahaan_profile,
            judul="Magang",
            deskripsi="x",
            status_aktif=True,
        )
        self.client.force_login(self.mahasiswa)

    def _post(self):
        return self.client.post(reverse("lowongan:apply", args=[self.lowongan.pk]))

    def test_apply_is_rate_limited_per_user(self):
        self.assertEqual(self._post().status_code, 302)
        self.assertEqual(self._post().status_code, 302)
        self.assertEqual(self._post().status_code, 429)
        self.assertEqual(Lamaran.objects.count(), 1)

        events = self.events("rate_limited")
        self.assertEqual(events[0]["endpoint"], "lamar")
        self.assertEqual(events[0]["user_id"], self.mahasiswa.pk)


@override_settings(
    RATE_LIMIT_ENABLED=True, RATE_LIMITS={"cv_upload": {"user": "2/3600"}}
)
class CvUploadRateLimitTests(RateLimitTestMixin, TestCase):
    def setUp(self):
        super().setUp()
        self._tmpdir = tempfile.mkdtemp()
        self._override = override_settings(MEDIA_ROOT=self._tmpdir)
        self._override.enable()
        self.mahasiswa = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.client.force_login(self.mahasiswa)

    def tearDown(self):
        self._override.disable()
        shutil.rmtree(self._tmpdir, ignore_errors=True)
        super().tearDown()

    def _post(self):
        upload = SimpleUploadedFile("cv.pdf", PDF_BYTES, content_type="application/pdf")
        return self.client.post(reverse("mahasiswa:cv_upload"), {"cv_file": upload})

    def test_cv_upload_is_rate_limited_per_user(self):
        self.assertEqual(self._post().status_code, 302)
        self.assertEqual(self._post().status_code, 302)
        self.assertEqual(self._post().status_code, 429)

        events = self.events("rate_limited")
        self.assertEqual(events[0]["endpoint"], "cv_upload")
        self.assertEqual(events[0]["user_id"], self.mahasiswa.pk)
