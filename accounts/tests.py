"""Authentication tests: registration, login, throttle, password change,
role-based access control and structured security logging."""
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.decorators import mahasiswa_required
from core.logtest import LogCaptureMixin

User = get_user_model()


class RegisterTests(LogCaptureMixin, TestCase):
    def test_get_register_page(self):
        response = self.client.get(reverse("accounts:register"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Buat Akun Baru")

    def test_register_creates_user_with_role_and_logs(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "email": "dosen@example.com",
                "role": "perusahaan",
                "password1": "SangatRahasia2026!",
                "password2": "SangatRahasia2026!",
            },
        )
        self.assertRedirects(response, reverse("accounts:login"))
        user = User.objects.get(email="dosen@example.com")
        self.assertEqual(user.role, "perusahaan")
        self.assertTrue(user.check_password("SangatRahasia2026!"))
        logged = self.events("register_success")
        self.assertEqual(len(logged), 1)
        self.assertEqual(logged[0]["email"], "dosen@example.com")
        self.assertEqual(logged[0]["role"], "perusahaan")

    def test_register_rejects_short_password(self):
        response = self.client.post(
            reverse("accounts:register"),
            {
                "email": "lemah@example.com",
                "role": "mahasiswa",
                "password1": "pendek",
                "password2": "pendek",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(email="lemah@example.com").exists())

    def test_register_rejects_duplicate_email(self):
        User.objects.create_user("dup@example.com", "SangatRahasia2026!")
        response = self.client.post(
            reverse("accounts:register"),
            {
                "email": "dup@example.com",
                "role": "mahasiswa",
                "password1": "SangatRahasia2026!",
                "password2": "SangatRahasia2026!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(email="dup@example.com").count(), 1)


class LoginTests(LogCaptureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            "budi@example.com", "SangatRahasia2026!", role="mahasiswa"
        )

    def test_login_success_redirects_and_logs(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "budi@example.com", "password": "SangatRahasia2026!"},
        )
        self.assertEqual(response.status_code, 302)
        logged = self.events("login_success")
        self.assertEqual(len(logged), 1)
        self.assertEqual(logged[0]["user_id"], self.user.pk)
        self.assertEqual(logged[0]["role"], "mahasiswa")

    def test_login_failure_uses_generic_message_and_logs(self):
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "budi@example.com", "password": "salah-sekali"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Email atau kata sandi salah")
        # The same generic message also applies to unknown emails (no enumeration).
        response2 = self.client.post(
            reverse("accounts:login"),
            {"username": "tidak-ada@example.com", "password": "salah-sekali"},
        )
        self.assertContains(response2, "Email atau kata sandi salah")
        self.assertTrue(self.events("login_failed"))

    @override_settings(AXES_FAILURE_LIMIT=3, AXES_COOLOFF_TIME=1)
    def test_account_locked_after_repeated_failures(self):
        for _ in range(3):
            self.client.post(
                reverse("accounts:login"),
                {"username": "budi@example.com", "password": "salah-sekali"},
            )
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "budi@example.com", "password": "salah-sekali"},
        )
        self.assertEqual(response.status_code, 429)
        locked = self.events("account_locked")
        self.assertTrue(locked)
        self.assertEqual(locked[0]["email"], "budi@example.com")


class LogoutTests(LogCaptureMixin, TestCase):
    def test_logout_logs_event(self):
        user = User.objects.create_user("keluar@example.com", "SangatRahasia2026!", role="mahasiswa")
        self.client.force_login(user)
        response = self.client.post(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.events("logout"))


class PasswordChangeTests(LogCaptureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            "ganti@example.com", "SangatRahasia2026!", role="mahasiswa"
        )

    def test_password_change_requires_login(self):
        response = self.client.get(reverse("accounts:password_change"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_password_change_success_logs_event(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": "SangatRahasia2026!",
                "new_password1": "KataSandiBaru2026!",
                "new_password2": "KataSandiBaru2026!",
            },
        )
        self.assertRedirects(response, reverse("accounts:password_change_done"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("KataSandiBaru2026!"))
        self.assertEqual(len(self.events("password_changed")), 1)


class RoleRequiredTests(LogCaptureMixin, TestCase):
    def _dummy_view(self):
        @mahasiswa_required
        def view(request):
            from django.http import HttpResponse

            return HttpResponse("ok")

        return view

    def test_anonymous_is_redirected_to_login(self):
        from django.test import RequestFactory

        request = RequestFactory().get("/rahasia/")
        request.user = mock.Mock(is_authenticated=False)
        response = self._dummy_view()(request)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_wrong_role_is_denied(self):
        perusahaan = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        from django.test import RequestFactory

        request = RequestFactory().get("/rahasia/")
        request.user = perusahaan
        with self.assertRaises(PermissionDenied):
            self._dummy_view()(request)

    def test_correct_role_is_allowed(self):
        mahasiswa = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        from django.test import RequestFactory

        request = RequestFactory().get("/rahasia/")
        request.user = mahasiswa
        response = self._dummy_view()(request)
        self.assertEqual(response.status_code, 200)
