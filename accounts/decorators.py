"""Role-based access-control helpers.

``role_required`` raises ``PermissionDenied`` (-> HTTP 403) for authenticated
users with the wrong role, and redirects anonymous users to the login page.
The 403 is picked up by ``core.middleware.SecurityLogMiddleware`` and logged as
an ``access_denied`` event.
"""
from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def role_required(*roles):
    """Allow only users whose ``role`` is one of ``roles``."""

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if user.is_superuser or user.role in roles:
                return view_func(request, *args, **kwargs)
            raise PermissionDenied("Anda tidak memiliki hak akses untuk halaman ini.")

        return _wrapped

    return decorator


mahasiswa_required = role_required("mahasiswa")
perusahaan_required = role_required("perusahaan")
