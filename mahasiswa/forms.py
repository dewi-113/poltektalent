"""Mahasiswa profile forms."""
from django import forms

from .models import MahasiswaProfile
from .validators import validate_cv_file


class MahasiswaProfileForm(forms.ModelForm):
    class Meta:
        model = MahasiswaProfile
        fields = [
            "nama",
            "nim",
            "prodi",
            "semester",
            "bio",
            "skill",
            "github_url",
            "linkedin_url",
        ]
        widgets = {
            "bio": forms.Textarea(attrs={"rows": 4}),
            "skill": forms.Textarea(
                attrs={"rows": 2, "placeholder": "Contoh: Python, JavaScript, SQL"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            existing = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = f"{existing} form-control".strip()
        self.fields["semester"].widget.attrs["min"] = 1


class CvUploadForm(forms.ModelForm):
    """Upload/replace the logged-in student's CV with strict validation."""

    cv_file = forms.FileField(
        label="CV (PDF)",
        validators=[validate_cv_file],
        widget=forms.ClearableFileInput(
            attrs={
                "accept": ".pdf,application/pdf",
                "class": "form-control",
            }
        ),
        help_text="Hanya berkas PDF. Ukuran maksimal mengikuti kebijakan server.",
    )

    class Meta:
        model = MahasiswaProfile
        fields = ["cv_file"]
