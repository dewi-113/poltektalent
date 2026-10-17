"""Application-level Prometheus gauges for Poltektalent.

These complement the HTTP/process metrics registered automatically by
``django-prometheus`` by exposing a few domain counters that are cheap to
compute and useful on a SOC dashboard (how many students, companies, open
vacancies and applications exist right now).

``refresh()`` is called by the ``/metrics`` view before the exposition is
rendered so the values are always current at scrape time.
"""
from prometheus_client import Gauge

USERS = Gauge(
    "poltektalent_users_total",
    "Jumlah pengguna terdaftar berdasarkan peran.",
    ["role"],
)
LOWONGAN = Gauge(
    "poltektalent_lowongan_total",
    "Jumlah lowongan berdasarkan status aktif.",
    ["status"],
)
LAMARAN = Gauge(
    "poltektalent_lamaran_total",
    "Jumlah lamaran berdasarkan status.",
    ["status"],
)

# Pre-declared label values so every series exists even at zero (a fresh
# deployment still exports them, keeping dashboards/alerts stable).
_USER_ROLES = ["mahasiswa", "perusahaan", "none"]
_LOWONGAN_STATUS = ["aktif", "nonaktif"]
_LAMARAN_STATUS = ["dikirim", "diproses", "diterima", "ditolak"]


def refresh():
    """Recompute all domain gauges from the database."""
    from django.contrib.auth import get_user_model
    from django.db.models import Count

    from lowongan.models import Lamaran, Lowongan

    User = get_user_model()

    USERS.clear()
    role_counts = {
        (row["role"] or "none"): row["count"]
        for row in User.objects.values("role").annotate(count=Count("id"))
    }
    for role in _USER_ROLES:
        USERS.labels(role=role).set(role_counts.get(role, 0))

    LOWONGAN.clear()
    lowongan_counts = {
        ("aktif" if row["status_aktif"] else "nonaktif"): row["count"]
        for row in Lowongan.objects.values("status_aktif").annotate(count=Count("id"))
    }
    for status in _LOWONGAN_STATUS:
        LOWONGAN.labels(status=status).set(lowongan_counts.get(status, 0))

    LAMARAN.clear()
    lamaran_counts = {
        row["status"]: row["count"]
        for row in Lamaran.objects.values("status").annotate(count=Count("id"))
    }
    for status in _LAMARAN_STATUS:
        LAMARAN.labels(status=status).set(lamaran_counts.get(status, 0))
