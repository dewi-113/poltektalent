"""Small reusable helpers for Poltektalent."""
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator

# Default page size for every paginated list view.
PAGE_SIZE = 20


def paginate(request, queryset, per_page=PAGE_SIZE):
    """Paginate ``queryset`` and return the context needed by the templates.

    ``?page=`` is read from the query string. Invalid values (non-integer or
    out of range) are handled safely by ``Paginator.get_page`` which falls back
    to the first/last page instead of raising a 500 error.

    Returns a dict with:
      * ``page_obj``    – the current ``Page``,
      * ``querystring`` – the current filters (``?q=``/``?bidang=``/``?lokasi=``)
        without ``page``, so pagination links keep the active search,
      * ``page_range``  – an elided page range for the pagination widget.
    """
    paginator = Paginator(queryset, per_page)
    page_obj = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)

    return {
        "page_obj": page_obj,
        "querystring": params.urlencode(),
        "page_range": paginator.get_elided_page_range(page_obj.number),
    }


def human_readable_size(num_bytes):
    """Return a compact human readable size string (e.g. ``1.9 MB``)."""
    size = float(num_bytes or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            if unit == "B":
                return f"{int(size)} {unit}"
            return f"{size:.1f} {unit}"
        size /= 1024


def deny(request, **context):
    """Abort a request with HTTP 403 and attach context for the audit log.

    Raises ``PermissionDenied`` (turned into a 403 by Django). The extra
    ``context`` is picked up by ``SecurityLogMiddleware`` and stored on the
    ``access_denied`` event, e.g. ``resource="lowongan", resource_id=42`` so an
    attempted IDOR can be traced precisely.
    """
    request.security_log_extra = context
    raise PermissionDenied("Anda tidak berhak mengakses sumber daya ini.")
