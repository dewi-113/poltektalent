from django.contrib import admin

from .models import MahasiswaProfile


@admin.register(MahasiswaProfile)
class MahasiswaProfileAdmin(admin.ModelAdmin):
    list_display = ("nama", "nim", "prodi", "semester", "has_cv")
    search_fields = ("nama", "nim", "user__email")
    list_filter = ("prodi", "semester")

    @admin.display(boolean=True, description="CV")
    def has_cv(self, obj):
        return bool(obj.cv_file)
