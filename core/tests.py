"""Landing page, health check, metrics, seed command and security helper tests."""
from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from core.logtest import LogCaptureMixin
from core.security_logger import get_client_ip, log_event
from lowongan.models import Lamaran, Lowongan

User = get_user_model()


class LandingPageTests(TestCase):
    def setUp(self):
        self.company_user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.company = self.company_user.perusahaan_profile

    def test_index_renders_for_anonymous(self):
        response = self.client.get(reverse("index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Poltektalent")

    def test_index_lists_latest_open_vacancy(self):
        Lowongan.objects.create(
            perusahaan=self.company, judul="Magang Keamanan Siber", deskripsi="x"
        )
        response = self.client.get(reverse("index"))
        self.assertContains(response, "Magang Keamanan Siber")

    def test_index_hides_inactive_vacancy(self):
        Lowongan.objects.create(
            perusahaan=self.company,
            judul="Magang Ditutup",
            deskripsi="x",
            status_aktif=False,
        )
        response = self.client.get(reverse("index"))
        self.assertNotContains(response, "Magang Ditutup")


class HealthCheckTests(TestCase):
    def test_healthz_returns_ok(self):
        response = self.client.get(reverse("healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")


class MetricsTests(TestCase):
    def test_metrics_exposes_domain_gauges(self):
        response = self.client.get(reverse("metrics"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/plain"))
        body = response.content.decode()
        self.assertIn("poltektalent_users_total", body)
        self.assertIn("poltektalent_lowongan_total", body)
        self.assertIn("poltektalent_lamaran_total", body)

    def test_gauges_reflect_data(self):
        company = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        Lowongan.objects.create(perusahaan=company.perusahaan_profile, judul="X", deskripsi="y")
        response = self.client.get(reverse("metrics"))
        body = response.content.decode()
        self.assertIn('poltektalent_users_total{role="perusahaan"} 1.0', body)
        self.assertIn('poltektalent_lowongan_total{status="aktif"} 1.0', body)

    @override_settings(METRICS_TOKEN="s3cr3t-token")
    def test_metrics_requires_token_when_configured(self):
        response = self.client.get(reverse("metrics"))
        self.assertEqual(response.status_code, 403)

    @override_settings(METRICS_TOKEN="s3cr3t-token")
    def test_metrics_accepts_bearer_token(self):
        response = self.client.get(
            reverse("metrics"), headers={"Authorization": "Bearer s3cr3t-token"}
        )
        self.assertEqual(response.status_code, 200)

    @override_settings(METRICS_TOKEN="s3cr3t-token")
    def test_metrics_accepts_query_token(self):
        response = self.client.get(reverse("metrics"), {"token": "s3cr3t-token"})
        self.assertEqual(response.status_code, 200)

    @override_settings(METRICS_TOKEN="s3cr3t-token")
    def test_metrics_rejects_wrong_token(self):
        response = self.client.get(
            reverse("metrics"), headers={"Authorization": "Bearer wrong"}
        )
        self.assertEqual(response.status_code, 403)


class SeedDemoTests(TestCase):
    def _run(self, *args):
        # The test runner forces DEBUG=False, so the command needs --force.
        out = StringIO()
        call_command("seed_demo", "--force", *args, stdout=out)
        return out.getvalue()

    def test_refuses_without_force_when_debug_false(self):
        out = StringIO()
        err = StringIO()
        with override_settings(DEBUG=False):
            call_command("seed_demo", stdout=out, stderr=err)
        self.assertIn("DEBUG=False", err.getvalue())
        self.assertEqual(User.objects.filter(email__endswith="@demo.poltektalent.test").count(), 0)

    def test_force_runs_even_when_debug_false(self):
        with override_settings(DEBUG=False):
            self._run()
        self.assertEqual(Lowongan.objects.count(), 6)

    def test_seed_creates_demo_data(self):
        self._run()
        self.assertEqual(User.objects.filter(email__endswith="@demo.poltektalent.test").count(), 8)
        self.assertEqual(Lowongan.objects.count(), 6)
        self.assertEqual(Lamaran.objects.count(), 6)

    def test_seed_is_idempotent(self):
        self._run()
        self._run()
        self.assertEqual(Lowongan.objects.count(), 6)
        self.assertEqual(Lamaran.objects.count(), 6)

    def test_fresh_wipes_then_recreates(self):
        self._run()
        self._run("--fresh")
        self.assertEqual(Lowongan.objects.count(), 6)

    def test_superuser_flag_creates_admin(self):
        self._run("--superuser")
        self.assertTrue(
            User.objects.filter(
                email="admin@demo.poltektalent.test", is_superuser=True
            ).exists()
        )

    def test_seeded_student_can_log_in(self):
        self._run()
        response = self.client.post(
            reverse("accounts:login"),
            {"username": "budi@demo.poltektalent.test", "password": "DemoPass2026!"},
        )
        self.assertRedirects(
            response,
            reverse("accounts:dashboard_redirect"),
            fetch_redirect_response=False,
        )


@override_settings(TRUSTED_PROXIES=["10.0.0.0/8"])
class ClientIpResolverTests(TestCase):
    def setUp(self):
        self.rf = RequestFactory()

    def _ip(self, remote, **headers):
        request = self.rf.get("/", REMOTE_ADDR=remote, **headers)
        return get_client_ip(request)

    def test_untrusted_peer_ignores_forwarded_headers(self):
        # A forged CF/XFF header from an untrusted IP must never be believed.
        self.assertEqual(
            self._ip(
                "203.0.113.9",
                HTTP_CF_CONNECTING_IP="1.2.3.4",
                HTTP_X_FORWARDED_FOR="5.6.7.8",
            ),
            "203.0.113.9",
        )

    def test_trusted_peer_prefers_cf_connecting_ip(self):
        self.assertEqual(
            self._ip(
                "10.0.0.5",
                HTTP_CF_CONNECTING_IP="1.2.3.4",
                HTTP_X_FORWARDED_FOR="9.9.9.9",
            ),
            "1.2.3.4",
        )

    def test_trusted_peer_uses_rightmost_non_proxy_xff(self):
        # The right-most hop is one of our proxies, so skip it and take the
        # closest real client (the entry just before it).
        self.assertEqual(
            self._ip("10.0.0.5", HTTP_X_FORWARDED_FOR="198.51.100.1, 10.0.0.7"),
            "198.51.100.1",
        )

    def test_trusted_peer_without_headers_falls_back_to_peer(self):
        self.assertEqual(self._ip("10.0.0.5"), "10.0.0.5")

    def test_invalid_forwarded_entries_are_skipped(self):
        self.assertEqual(
            self._ip("10.0.0.5", HTTP_X_FORWARDED_FOR="not-an-ip, 203.0.113.20"),
            "203.0.113.20",
        )

    @override_settings(TRUSTED_PROXIES=[])
    def test_no_trusted_proxies_means_remote_addr_wins(self):
        self.assertEqual(
            self._ip("10.0.0.5", HTTP_CF_CONNECTING_IP="1.2.3.4"),
            "10.0.0.5",
        )


class LogEnvelopeTests(LogCaptureMixin, TestCase):
    def test_every_event_carries_app_and_env(self):
        log_event("unit_test_event")
        events = self.events("unit_test_event")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["app"], "poltektalent")
        self.assertIn("env", events[0])
        self.assertTrue(events[0]["env"])


class StaticPagesTests(TestCase):
    def test_about_page_renders(self):
        response = self.client.get(reverse("about"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Tentang Poltektalent")
        self.assertContains(response, "PBLRKS321")

    def test_faq_page_renders(self):
        response = self.client.get(reverse("faq"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Pertanyaan Umum")

    def test_terms_page_renders(self):
        response = self.client.get(reverse("terms"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Syarat")

    def test_privacy_page_renders(self):
        response = self.client.get(reverse("privacy"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kebijakan Privasi")


class SeoTests(TestCase):
    def setUp(self):
        self.company_user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.vacancy = Lowongan.objects.create(
            perusahaan=self.company_user.perusahaan_profile,
            judul="Magang SEO",
            deskripsi="x",
        )

    def test_robots_txt_points_to_sitemap(self):
        response = self.client.get("/robots.txt")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response["Content-Type"].startswith("text/plain"))
        self.assertIn("Sitemap:", response.content.decode())

    def test_sitemap_lists_public_and_vacancy_urls(self):
        response = self.client.get(reverse("django.contrib.sitemaps.views.sitemap"))
        self.assertEqual(response.status_code, 200)
        body = response.content.decode()
        self.assertIn(reverse("lowongan:list"), body)
        self.assertIn(reverse("lowongan:detail", args=[self.vacancy.pk]), body)


class ErrorPageTests(TestCase):
    def test_404_uses_custom_template(self):
        response = self.client.get("/halaman-ini-tidak-ada/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Halaman tidak ditemukan", status_code=404)

    def test_403_uses_custom_template(self):
        owner = User.objects.create_user(
            "owner@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        intruder = User.objects.create_user(
            "intruder@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        lowongan = Lowongan.objects.create(
            perusahaan=owner.perusahaan_profile, judul="Milik Owner", deskripsi="x"
        )
        self.client.force_login(intruder)
        response = self.client.get(reverse("lowongan:update", args=[lowongan.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Akses ditolak", status_code=403)
