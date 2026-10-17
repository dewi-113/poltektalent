"""Lowongan views.

Public (no login):
    lowongan_list   - published vacancies with search / filters
    lowongan_detail - single published vacancy

Mahasiswa only:
    lamar           - submit an application to a vacancy

Perusahaan only (ownership enforced -> anti-IDOR):
    lowongan_mine / lowongan_create / lowongan_update / lowongan_delete
    pelamar_list / pelamar_detail / lamaran_status_update
"""
from django.contrib import messages
from django.db.models import F, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import mahasiswa_required, perusahaan_required
from core.ratelimit import rate_limit
from core.security_logger import log_event
from core.utils import deny, paginate

from .forms import LamaranStatusForm, LowonganForm
from .models import Lamaran, Lowongan


def _published():
    return Lowongan.objects.filter(status_aktif=True).select_related("perusahaan")


def lowongan_list(request):
    """Public list with ?q= search, ?bidang= / ?lokasi= filters, ?urutkan= sort
    and ?tersedia=1 to hide vacancies whose deadline has passed."""
    queryset = _published()

    query = request.GET.get("q", "").strip()
    bidang = request.GET.get("bidang", "").strip()
    lokasi = request.GET.get("lokasi", "").strip()
    urutkan = request.GET.get("urutkan", "").strip()
    tersedia = request.GET.get("tersedia", "").strip()

    if query:
        queryset = queryset.filter(
            Q(judul__icontains=query)
            | Q(deskripsi__icontains=query)
            | Q(requirement__icontains=query)
            | Q(lokasi__icontains=query)
            | Q(bidang__icontains=query)
            | Q(perusahaan__nama__icontains=query)
        )
    if bidang:
        queryset = queryset.filter(bidang__iexact=bidang)
    if lokasi:
        queryset = queryset.filter(lokasi__icontains=lokasi)
    if tersedia:
        # Keep only vacancies that are still open: no deadline, or a future one.
        queryset = queryset.filter(
            Q(deadline__isnull=True) | Q(deadline__gte=timezone.localdate())
        )

    # Sorting. Unknown values fall back to the model default (-created_at).
    sort_map = {
        "terbaru": ("-created_at",),
        "deadline": (F("deadline").asc(nulls_last=True), "-created_at"),
        "kuota": ("-kuota", "-created_at"),
    }
    if urutkan in sort_map:
        queryset = queryset.order_by(*sort_map[urutkan])

    context = {
        "q": query,
        "bidang": bidang,
        "lokasi": lokasi,
        "urutkan": urutkan,
        "tersedia": tersedia,
        "bidang_choices": (
            _published()
            .exclude(bidang="")
            .values_list("bidang", flat=True)
            .distinct()
            .order_by("bidang")
        ),
    }
    context.update(paginate(request, queryset))
    # Keep the historic template/test context name pointing at the current page.
    context["lowongan_list"] = context["page_obj"]
    return render(request, "lowongan/public_list.html", context)


def lowongan_detail(request, pk):
    """Public detail page for a single published vacancy."""
    lowongan = get_object_or_404(_published(), pk=pk)

    has_applied = False
    if request.user.is_authenticated and request.user.is_mahasiswa:
        has_applied = Lamaran.objects.filter(
            mahasiswa=request.user.mahasiswa_profile, lowongan=lowongan
        ).exists()

    return render(
        request,
        "lowongan/public_detail.html",
        {"lowongan": lowongan, "has_applied": has_applied},
    )


# ---------------------------------------------------------------------------
# Perusahaan CRUD
# ---------------------------------------------------------------------------
@perusahaan_required
def lowongan_mine(request):
    """The company's own vacancies (including inactive ones), paginated."""
    queryset = (
        Lowongan.objects.filter(perusahaan=request.user.perusahaan_profile)
        .select_related("perusahaan")
    )
    context = paginate(request, queryset)
    context["lowongan_list"] = context["page_obj"]
    return render(request, "lowongan/dashboard_list.html", context)


def _get_owned_lowongan(request, pk):
    """Fetch a vacancy and enforce ownership.

    404 when it does not exist; 403 (logged as ``access_denied`` with resource
    context) when it belongs to another company — an explicit IDOR defence.
    """
    lowongan = get_object_or_404(Lowongan, pk=pk)
    if lowongan.perusahaan_id != request.user.perusahaan_profile.pk:
        deny(request, resource="lowongan", resource_id=pk, reason="not_owner")
    return lowongan


@perusahaan_required
def lowongan_create(request):
    company = request.user.perusahaan_profile
    if request.method == "POST":
        form = LowonganForm(request.POST)
        if form.is_valid():
            lowongan = form.save(commit=False)
            lowongan.perusahaan = company
            lowongan.save()
            log_event(
                "lowongan_created",
                request=request,
                user=request.user,
                resource="lowongan",
                resource_id=lowongan.pk,
            )
            messages.success(request, "Lowongan berhasil dibuat.")
            return redirect("lowongan:mine")
    else:
        form = LowonganForm()
    return render(request, "lowongan/form.html", {"form": form, "mode": "create"})


@perusahaan_required
def lowongan_update(request, pk):
    lowongan = _get_owned_lowongan(request, pk)
    if request.method == "POST":
        form = LowonganForm(request.POST, instance=lowongan)
        if form.is_valid():
            form.save()
            log_event(
                "lowongan_updated",
                request=request,
                user=request.user,
                resource="lowongan",
                resource_id=lowongan.pk,
            )
            messages.success(request, "Lowongan berhasil diperbarui.")
            return redirect("lowongan:mine")
    else:
        form = LowonganForm(instance=lowongan)
    return render(
        request,
        "lowongan/form.html",
        {"form": form, "mode": "update", "lowongan": lowongan},
    )


@perusahaan_required
def lowongan_delete(request, pk):
    lowongan = _get_owned_lowongan(request, pk)
    if request.method == "POST":
        resource_id = lowongan.pk
        lowongan.delete()
        log_event(
            "lowongan_deleted",
            request=request,
            user=request.user,
            resource="lowongan",
            resource_id=resource_id,
        )
        messages.success(request, "Lowongan berhasil dihapus.")
        return redirect("lowongan:mine")
    return render(request, "lowongan/confirm_delete.html", {"lowongan": lowongan})


# ---------------------------------------------------------------------------
# Mahasiswa: apply
# ---------------------------------------------------------------------------
@mahasiswa_required
@rate_limit("lamar")
def lamar(request, pk):
    """Submit an application. POST only; duplicate-safe via unique constraint."""
    lowongan = get_object_or_404(Lowongan, pk=pk)

    if request.method != "POST":
        return redirect("lowongan:detail", pk=pk)

    if not lowongan.is_open:
        messages.error(request, "Lowongan sudah ditutup atau kedaluwarsa.")
        return redirect("lowongan:detail", pk=pk)

    mahasiswa = request.user.mahasiswa_profile
    lamaran, created = Lamaran.objects.get_or_create(
        mahasiswa=mahasiswa, lowongan=lowongan
    )
    if not created:
        messages.info(request, "Anda sudah melamar lowongan ini.")
        return redirect("lowongan:detail", pk=pk)

    log_event(
        "lamaran_submitted",
        request=request,
        user=request.user,
        resource="lamaran",
        resource_id=lamaran.pk,
        lowongan_id=lowongan.pk,
    )
    messages.success(request, "Lamaran berhasil dikirim.")
    return redirect("mahasiswa:dashboard")


# ---------------------------------------------------------------------------
# Perusahaan: applicants for own vacancies
# ---------------------------------------------------------------------------
@perusahaan_required
def pelamar_list(request, pk):
    """Applicants of a vacancy owned by the logged-in company (anti-IDOR)."""
    lowongan = _get_owned_lowongan(request, pk)
    lamaran_qs = lowongan.lamaran.select_related("mahasiswa", "mahasiswa__user")
    context = paginate(request, lamaran_qs)
    context["lowongan"] = lowongan
    context["lamaran_list"] = context["page_obj"]
    return render(request, "lowongan/pelamar_list.html", context)


def _get_owned_lamaran(request, pk):
    """Fetch an application and enforce that its vacancy belongs to us."""
    lamaran = get_object_or_404(
        Lamaran.objects.select_related("lowongan", "mahasiswa", "mahasiswa__user"),
        pk=pk,
    )
    if lamaran.lowongan.perusahaan_id != request.user.perusahaan_profile.pk:
        deny(request, resource="lamaran", resource_id=pk, reason="not_owner")
    return lamaran


@perusahaan_required
def pelamar_detail(request, pk):
    """Read an applicant's profile; only for applications to our own vacancy."""
    lamaran = _get_owned_lamaran(request, pk)
    status_form = LamaranStatusForm(instance=lamaran)
    return render(
        request,
        "lowongan/pelamar_detail.html",
        {"lamaran": lamaran, "status_form": status_form},
    )


@perusahaan_required
def lamaran_status_update(request, pk):
    """Change an application's status; only the owning company may do so."""
    lamaran = _get_owned_lamaran(request, pk)

    if request.method != "POST":
        return redirect("lowongan:pelamar_detail", pk=pk)

    # Capture the old status BEFORE form validation: a ModelForm writes the
    # cleaned values onto its instance during ``is_valid()``.
    previous_status = lamaran.status

    form = LamaranStatusForm(request.POST, instance=lamaran)
    if form.is_valid():
        lamaran = form.save()
        if previous_status != lamaran.status:
            log_event(
                "lamaran_status_changed",
                request=request,
                user=request.user,
                resource="lamaran",
                resource_id=lamaran.pk,
                previous_status=previous_status,
                new_status=lamaran.status,
            )
        messages.success(request, "Status lamaran diperbarui.")
    else:
        messages.error(request, "Status tidak valid.")
    return redirect("lowongan:pelamar_detail", pk=pk)
