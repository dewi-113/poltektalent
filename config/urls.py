"""Root URL configuration for Poltektalent."""
from django.conf import settings
from django.contrib import admin
from django.contrib.sitemaps import views as sitemap_views
from django.urls import include, path

from core import views as core_views
from core.sitemaps import sitemaps

urlpatterns = [
    path("", core_views.index, name="index"),
    path("healthz", core_views.healthz, name="healthz"),
    path("metrics", core_views.metrics_view, name="metrics"),
    # SEO: crawler directives + machine-readable sitemap.
    path("robots.txt", core_views.robots_txt, name="robots_txt"),
    path(
        "sitemap.xml",
        sitemap_views.sitemap,
        {"sitemaps": sitemaps},
        name="django.contrib.sitemaps.views.sitemap",
    ),
    # Static informational pages.
    path("tentang/", core_views.about, name="about"),
    path("faq/", core_views.faq, name="faq"),
    path("syarat-ketentuan/", core_views.terms, name="terms"),
    path("kebijakan-privasi/", core_views.privacy, name="privacy"),
    path("auth/", include("accounts.urls")),
    path("mahasiswa/", include("mahasiswa.urls")),
    path("perusahaan/", include("perusahaan.urls")),
    path("lowongan/", include("lowongan.urls")),
    # Admin is intentionally mounted on a non-default, env-controlled path.
    path(settings.ADMIN_URL, admin.site.urls),
]
