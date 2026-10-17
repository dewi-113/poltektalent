from django.contrib import admin

from .models import Lamaran, Lowongan


@admin.register(Lowongan)
class LowonganAdmin(admin.ModelAdmin):
    list_display = ("judul", "perusahaan", "bidang", "lokasi", "kuota", "deadline", "status_aktif")
    list_filter = ("status_aktif", "bidang")
    search_fields = ("judul", "deskripsi", "perusahaan__nama")
    date_hierarchy = "created_at"


@admin.register(Lamaran)
class LamaranAdmin(admin.ModelAdmin):
    list_display = ("mahasiswa", "lowongan", "status", "created_at")
    list_filter = ("status",)
    search_fields = ("mahasiswa__nama", "mahasiswa__user__email", "lowongan__judul")
    date_hierarchy = "created_at"
