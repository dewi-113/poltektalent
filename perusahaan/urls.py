from django.urls import path

from . import views

app_name = "perusahaan"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("profil/", views.profile, name="profile"),
    path("profil/edit/", views.profile_edit, name="profile_edit"),
]
