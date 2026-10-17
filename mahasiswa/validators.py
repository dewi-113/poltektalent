"""Secure file-upload validators (Stage 6: CV handling).

The CV is the only user-supplied file in the system, so it is validated on
three independent layers to defend against malicious uploads:

1. **size**      – reject anything larger than ``CV_MAX_BYTES`` (DoS / storage abuse).
2. **extension** – only ``.pdf`` (the original filename is still discarded on save;
   the real stored path is a random UUID, see ``models.cv_upload_to``).
3. **signature** – the first bytes must be the PDF magic number ``%PDF`` so a
   renamed ``.exe``/script cannot masquerade as a PDF (content sniffing bypass).

A declared content type is also checked when the client sends one, but the
magic-byte check is the authoritative one because ``Content-Type`` is trivial to
spoof.
"""
from django.conf import settings
from django.core.exceptions import ValidationError

from core.utils import human_readable_size

PDF_MAGIC = b"%PDF"
PDF_CONTENT_TYPE = "application/pdf"


def validate_cv_file(uploaded_file):
    """Validate an uploaded CV, raising ``ValidationError`` with a stable code.

    The ``code`` (``too_large``, ``bad_extension``, ``bad_content_type``,
    ``bad_signature``, ``empty``) is used as the ``reason`` of the
    ``file_upload_rejected`` security event so rejections are auditable.
    """
    if uploaded_file is None:
        return

    size = getattr(uploaded_file, "size", 0) or 0
    if size <= 0:
        raise ValidationError("Berkas kosong.", code="empty")

    max_bytes = getattr(settings, "CV_MAX_BYTES", 2 * 1024 * 1024)
    if size > max_bytes:
        raise ValidationError(
            f"Ukuran berkas melebihi batas {human_readable_size(max_bytes)}.",
            code="too_large",
        )

    name = (getattr(uploaded_file, "name", "") or "").lower()
    if not name.endswith(".pdf"):
        raise ValidationError("Berkas harus berformat PDF.", code="bad_extension")

    declared = (getattr(uploaded_file, "content_type", "") or "").lower()
    allowed = getattr(settings, "CV_ALLOWED_CONTENT_TYPES", {PDF_CONTENT_TYPE})
    if declared and declared not in allowed:
        raise ValidationError(
            "Tipe konten berkas tidak diizinkan.", code="bad_content_type"
        )

    # Authoritative check: verify the PDF magic number in the file header.
    try:
        uploaded_file.seek(0)
        header = uploaded_file.read(len(PDF_MAGIC))
    except (AttributeError, OSError):
        header = b""
    finally:
        try:
            uploaded_file.seek(0)
        except (AttributeError, OSError):
            pass

    if header != PDF_MAGIC:
        raise ValidationError(
            "Isi berkas bukan PDF yang valid.", code="bad_signature"
        )
