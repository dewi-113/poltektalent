from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("register/", views.register, name="register"),
    path("login/", views.PoltektalentLoginView.as_view(), name="login"),
    path("logout/", views.PoltektalentLogoutView.as_view(), name="logout"),
    path("dashboard/", views.dashboard_redirect, name="dashboard_redirect"),
    path(
        "password/change/",
        views.PoltektalentPasswordChangeView.as_view(),
        name="password_change",
    ),
    path(
        "password/change/done/",
        views.PoltektalentPasswordChangeDoneView.as_view(),
        name="password_change_done",
    ),
]
