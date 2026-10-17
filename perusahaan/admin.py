from django.contrib import admin

from .models import PerusahaanProfile


@admin.register(PerusahaanProfile)
class PerusahaanProfileAdmin(admin.ModelAdmin):
    list_display = ("nama", "bidang", "lokasi", "website")
    search_fields = ("nama", "bidang", "user__email")
    list_filter = ("bidang",)
