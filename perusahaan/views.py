"""Perusahaan-only views (profile). Role-gated with ``perusahaan_required``."""
from django.contrib import messages
from django.shortcuts import redirect, render

from accounts.decorators import perusahaan_required
from lowongan.models import Lamaran

from .forms import PerusahaanProfileForm
from .models import PerusahaanProfile


def _get_own_profile(user):
    """Return the profile owned by ``user`` (never looked up from a URL id)."""
    profile, _ = PerusahaanProfile.objects.get_or_create(user=user)
    return profile


@perusahaan_required
def dashboard(request):
    """Company dashboard: own vacancies and applicant counts only."""
    profile = _get_own_profile(request.user)
    lowongan_list = profile.lowongan.all()

    # Applicant count per vacancy for the logged-in company only.
    lamaran_qs = Lamaran.objects.filter(lowongan__perusahaan=profile)
    stats = {
        "total_lowongan": lowongan_list.count(),
        "lowongan_aktif": lowongan_list.filter(status_aktif=True).count(),
        "total_pelamar": lamaran_qs.count(),
        "diproses": lamaran_qs.filter(status="diproses").count(),
    }
    return render(
        request,
        "perusahaan/dashboard.html",
        {
            "profile": profile,
            "lowongan_list": lowongan_list,
            "stats": stats,
        },
    )


@perusahaan_required
def profile(request):
    """Read-only view of the logged-in company's own profile."""
    profile = _get_own_profile(request.user)
    return render(request, "perusahaan/profile.html", {"profile": profile})


@perusahaan_required
def profile_edit(request):
    """Edit the logged-in company's own profile (never someone else's)."""
    profile = _get_own_profile(request.user)

    if request.method == "POST":
        form = PerusahaanProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil berhasil disimpan.")
            return redirect("perusahaan:profile")
    else:
        form = PerusahaanProfileForm(instance=profile)

    return render(request, "perusahaan/profile_edit.html", {"form": form})
