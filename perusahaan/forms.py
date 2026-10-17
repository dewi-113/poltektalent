"""Perusahaan profile form."""
from django import forms

from .models import PerusahaanProfile


class PerusahaanProfileForm(forms.ModelForm):
    class Meta:
        model = PerusahaanProfile
        fields = ["nama", "bidang", "lokasi", "deskripsi", "website"]
        widgets = {
            "deskripsi": forms.Textarea(attrs={"rows": 5}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} form-control".strip()
