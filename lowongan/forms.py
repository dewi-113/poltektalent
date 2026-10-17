"""Lowongan forms (create / update for a company, and application status)."""
from django import forms

from .models import Lamaran, Lowongan


class LowonganForm(forms.ModelForm):
    class Meta:
        model = Lowongan
        fields = [
            "judul",
            "bidang",
            "deskripsi",
            "requirement",
            "lokasi",
            "kuota",
            "deadline",
            "status_aktif",
        ]
        widgets = {
            "deskripsi": forms.Textarea(attrs={"rows": 5}),
            "requirement": forms.Textarea(attrs={"rows": 4}),
            "deadline": forms.DateInput(attrs={"type": "date"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name, field in self.fields.items():
            if name == "status_aktif":
                field.widget.attrs["class"] = "form-check-input"
                continue
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} form-control".strip()
        self.fields["kuota"].widget.attrs["min"] = 1


class LamaranStatusForm(forms.ModelForm):
    """Companies may only change the ``status`` field of an application."""

    class Meta:
        model = Lamaran
        fields = ["status"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].widget.attrs["class"] = "form-select"

