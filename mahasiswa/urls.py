from django.urls import path

from . import views

app_name = "mahasiswa"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("profil/", views.profile, name="profile"),
    path("profil/edit/", views.profile_edit, name="profile_edit"),
    path("profil/cv/", views.cv_upload, name="cv_upload"),
    path("<int:pk>/cv/", views.cv_download, name="cv_download"),
]
