from django.urls import path

from . import views

app_name = "lowongan"

urlpatterns = [
    # Public
    path("", views.lowongan_list, name="list"),
    path("<int:pk>/", views.lowongan_detail, name="detail"),
    # Mahasiswa
    path("<int:pk>/lamar/", views.lamar, name="apply"),
    # Perusahaan management (distinct prefix to avoid clashing with <int:pk>)
    path("kelola/", views.lowongan_mine, name="mine"),
    path("kelola/baru/", views.lowongan_create, name="create"),
    path("kelola/<int:pk>/edit/", views.lowongan_update, name="update"),
    path("kelola/<int:pk>/hapus/", views.lowongan_delete, name="delete"),
    path("kelola/<int:pk>/pelamar/", views.pelamar_list, name="pelamar_list"),
    path(
        "kelola/pelamar/<int:pk>/",
        views.pelamar_detail,
        name="pelamar_detail",
    ),
    path(
        "kelola/pelamar/<int:pk>/status/",
        views.lamaran_status_update,
        name="lamaran_status",
    ),
]
