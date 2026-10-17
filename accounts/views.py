"""Authentication views.

Success/failure/lockout events are emitted by ``accounts.signals``. Only the
events without a reliable built-in signal (register_success, password_changed)
are logged here.
"""
from django.contrib import messages
from django.contrib.auth.views import (
    LoginView,
    LogoutView,
    PasswordChangeDoneView,
    PasswordChangeView,
)
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator

from core.ratelimit import rate_limit
from core.security_logger import log_event

from .forms import ChangePasswordForm, LoginForm, RegisterForm


class PoltektalentLoginView(LoginView):
    authentication_form = LoginForm
    template_name = "accounts/login.html"
    redirect_authenticated_user = True


class PoltektalentLogoutView(LogoutView):
    next_page = reverse_lazy("index")


@method_decorator(rate_limit("password_change"), name="dispatch")
class PoltektalentPasswordChangeView(PasswordChangeView):
    form_class = ChangePasswordForm
    template_name = "accounts/password_change.html"
    success_url = reverse_lazy("accounts:password_change_done")

    def form_valid(self, form):
        response = super().form_valid(form)
        log_event("password_changed", request=self.request, user=self.request.user)
        messages.success(self.request, "Kata sandi berhasil diubah.")
        return response


class PoltektalentPasswordChangeDoneView(PasswordChangeDoneView):
    template_name = "accounts/password_change_done.html"


def dashboard_redirect(request):
    """Send each authenticated user to the dashboard that matches their role."""
    user = request.user
    if not user.is_authenticated:
        return redirect("accounts:login")
    if user.is_mahasiswa:
        return redirect("mahasiswa:dashboard")
    if user.is_perusahaan:
        return redirect("perusahaan:dashboard")
    # Technical superusers / staff have no web role.
    return redirect("index")


@rate_limit("register")
def register(request):
    """Self-service registration with role selection."""
    if request.user.is_authenticated:
        return redirect("index")

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            log_event("register_success", request=request, user=user)
            messages.success(request, "Akun berhasil dibuat. Silakan masuk.")
            return redirect("accounts:login")
    else:
        form = RegisterForm()

    return render(request, "accounts/register.html", {"form": form})
