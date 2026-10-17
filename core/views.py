"""Core views: landing page, health check and Prometheus metrics."""
import secrets
from datetime import UTC, datetime

from django.conf import settings
from django.db import connection
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from core import metrics
from core.utils import deny


def index(request):
    """Landing page: hero, platform stats and the newest open vacancies."""
    # Imported lazily so ``core`` does not depend on feature apps at import time.
    from lowongan.models import Lowongan
    from mahasiswa.models import MahasiswaProfile
    from perusahaan.models import PerusahaanProfile

    published = Lowongan.objects.filter(status_aktif=True).select_related("perusahaan")
    stats = {
        "lowongan": published.count(),
        "perusahaan": PerusahaanProfile.objects.count(),
        "mahasiswa": MahasiswaProfile.objects.count(),
    }
    return render(
        request,
        "index.html",
        {"latest_lowongan": published[:3], "stats": stats},
    )


def about(request):
    """Static 'About' page describing the platform and the PBLRKS321 team."""
    return render(request, "pages/about.html")


def faq(request):
    """Static frequently-asked-questions page."""
    return render(request, "pages/faq.html")


def terms(request):
    """Static terms & conditions page."""
    return render(request, "pages/terms.html")


def privacy(request):
    """Static privacy policy page."""
    return render(request, "pages/privacy.html")


@require_GET
def robots_txt(request):
    """Serve ``/robots.txt`` pointing crawlers at the sitemap."""
    sitemap_url = request.build_absolute_uri("/sitemap.xml")
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /auth/",
        "Disallow: /mahasiswa/",
        "Disallow: /perusahaan/",
        "Disallow: /lowongan/kelola/",
        "",
        f"Sitemap: {sitemap_url}",
        "",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


def healthz(request):
    """Liveness/readiness probe.

    Returns 200 with ``{"status": "ok"}`` when the database answers, otherwise
    503 with ``{"status": "degraded"}``. Intentionally unauthenticated so that
    monitoring tools (and the SOC stack) can poll it.
    """
    db_status = "ok"
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        db_status = "error"

    payload = {
        "status": "ok" if db_status == "ok" else "degraded",
        "database": db_status,
        "time": datetime.now(UTC).isoformat(),
    }
    return JsonResponse(payload, status=200 if db_status == "ok" else 503)


@require_GET
def metrics_view(request):
    """Prometheus exposition endpoint.

    Optionally protected by a shared token (``METRICS_TOKEN``) accepted either as
    ``Authorization: Bearer <token>`` or ``?token=<token>``. When no token is
    configured the endpoint is public (intended for a trusted internal network).
    Unauthorised scrapes are rejected with 403 and logged as ``access_denied``.
    """
    token = getattr(settings, "METRICS_TOKEN", "")
    if token:
        header = request.headers.get("Authorization", "")
        supplied = header[7:] if header.startswith("Bearer ") else ""
        supplied = supplied or request.GET.get("token", "")
        if not secrets.compare_digest(supplied, token):
            deny(request, resource="metrics", reason="bad_token")

    metrics.refresh()
    return HttpResponse(generate_latest(), content_type=CONTENT_TYPE_LATEST)
