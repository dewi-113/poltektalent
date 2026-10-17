"""Mahasiswa-only views (profile) plus secure CV upload/download.

Role-gated with ``mahasiswa_required`` for the profile/upload endpoints. The
download endpoint is intentionally reachable by more than one role (the owner
*and* a company that received an application), so it uses plain ``login_required``
and enforces object-level authorisation itself.
"""
import os

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import get_valid_filename

from accounts.decorators import mahasiswa_required
from core.ratelimit import rate_limit
from core.security_logger import log_event
from core.utils import deny, paginate

from .forms import CvUploadForm, MahasiswaProfileForm
from .models import MahasiswaProfile


def _get_own_profile(user):
    """Return the profile owned by ``user`` (never looked up from a URL id)."""
    profile, _ = MahasiswaProfile.objects.get_or_create(user=user)
    return profile


@mahasiswa_required
def profile(request):
    """Read-only view of the logged-in student's own profile."""
    profile = _get_own_profile(request.user)
    return render(request, "mahasiswa/profile.html", {"profile": profile})


@mahasiswa_required
def dashboard(request):
    """Student dashboard: own applications and their statuses only."""
    profile = _get_own_profile(request.user)
    lamaran_qs = profile.lamaran.select_related(
        "lowongan", "lowongan__perusahaan"
    )
    stats = {
        "total": lamaran_qs.count(),
        "diproses": lamaran_qs.filter(status="diproses").count(),
        "diterima": lamaran_qs.filter(status="diterima").count(),
        "ditolak": lamaran_qs.filter(status="ditolak").count(),
    }
    context = paginate(request, lamaran_qs)
    context.update(
        {"profile": profile, "lamaran_list": context["page_obj"], "stats": stats}
    )
    return render(request, "mahasiswa/dashboard.html", context)


@mahasiswa_required
def profile_edit(request):
    """Edit the logged-in student's own profile (never someone else's)."""
    profile = _get_own_profile(request.user)

    if request.method == "POST":
        form = MahasiswaProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil berhasil disimpan.")
            return redirect("mahasiswa:profile")
    else:
        form = MahasiswaProfileForm(instance=profile)

    return render(request, "mahasiswa/profile_edit.html", {"form": form})


@mahasiswa_required
@rate_limit("cv_upload")
def cv_upload(request):
    """Upload/replace the logged-in student's CV (POST only)."""
    profile = _get_own_profile(request.user)

    if request.method != "POST":
        return render(
            request,
            "mahasiswa/cv_upload.html",
            {"form": CvUploadForm(instance=profile), "profile": profile},
        )

    # Capture the current stored filename BEFORE validating: a ModelForm writes
    # cleaned values (including the new upload) onto its instance during
    # ``is_valid()``, which would otherwise hide the old filename from us.
    old_name = profile.cv_file.name if profile.cv_file else None

    form = CvUploadForm(request.POST, request.FILES, instance=profile)
    if form.is_valid():
        profile = form.save()
        # Remove the previous file so replacing a CV does not leave orphans.
        if old_name and old_name != profile.cv_file.name:
            profile.cv_file.storage.delete(old_name)

        uploaded = profile.cv_file
        log_event(
            "file_upload_success",
            request=request,
            user=request.user,
            resource="cv",
            resource_id=profile.pk,
            stored_name=os.path.basename(uploaded.name),
            size_bytes=uploaded.size,
            content_type=getattr(uploaded, "content_type", None),
        )
        messages.success(request, "CV berhasil diunggah.")
        return redirect("mahasiswa:profile")

    uploaded = request.FILES.get("cv_file")
    # ``form.errors`` yields message strings, but ``as_data()`` yields the
    # ValidationError objects whose ``.code`` we use as the audit reason.
    cv_errors = form.errors.as_data().get("cv_file") or []
    reason = cv_errors[0].code if cv_errors else "invalid"
    log_event(
        "file_upload_rejected",
        level="warning",
        request=request,
        user=request.user,
        resource="cv",
        reason=reason,
        original_name=os.path.basename(uploaded.name)[:255] if uploaded else None,
        size_bytes=uploaded.size if uploaded else None,
    )
    messages.error(request, "CV tidak dapat diunggah. Periksa kembali berkas Anda.")
    return render(
        request, "mahasiswa/cv_upload.html", {"form": form, "profile": profile}
    )


def _can_access_cv(user, profile):
    """Authorise CV access: the owner, a superuser, or a company that has
    received an application from this student for one of *its own* vacancies."""
    if user.is_superuser or user.pk == profile.user_id:
        return True
    if getattr(user, "role", None) == "perusahaan":
        from lowongan.models import Lamaran  # local import avoids any import cycles

        return Lamaran.objects.filter(
            mahasiswa=profile,
            lowongan__perusahaan=user.perusahaan_profile,
        ).exists()
    return False


@login_required
def cv_download(request, pk):
    """Serve a CV through an authorisation check (never via a public URL)."""
    profile = get_object_or_404(
        MahasiswaProfile.objects.select_related("user"), pk=pk
    )

    if not _can_access_cv(request.user, profile):
        deny(request, resource="cv", resource_id=pk, reason="not_authorized")

    if not profile.cv_file or not profile.cv_file.storage.exists(profile.cv_file.name):
        raise Http404("CV tidak ditemukan.")

    actor_role = None
    if request.user.is_authenticated:
        if getattr(request.user, "is_superuser", False) or getattr(request.user, "is_staff", False):
            actor_role = "superuser" if getattr(request.user, "is_superuser", False) else "staff"
        else:
            actor_role = getattr(request.user, "role", None) or "user"

    log_event(
        "cv_download",
        request=request,
        user=request.user,
        resource="cv",
        resource_id=profile.pk,
        owner_id=profile.user_id,
        actor_role=actor_role,
    )

    base = profile.nama or profile.user.email or "cv"
    download_name = f"CV-{get_valid_filename(base)}.pdf"
    response = FileResponse(
        profile.cv_file.open("rb"),
        as_attachment=True,
        filename=download_name,
        content_type="application/pdf",
    )
    response["X-Content-Type-Options"] = "nosniff"
    return response
