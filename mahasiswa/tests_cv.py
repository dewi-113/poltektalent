"""Stage 6 tests: secure CV upload, download and anti-IDOR.

Uploaded files are written to a throwaway MEDIA_ROOT that is removed afterwards.
"""
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from core.logtest import LogCaptureMixin
from lowongan.models import Lamaran, Lowongan

User = get_user_model()

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


def make_pdf(name="cv.pdf", content=PDF_BYTES, content_type="application/pdf"):
    return SimpleUploadedFile(name, content, content_type=content_type)


class CvTestCase(LogCaptureMixin, TestCase):
    def setUp(self):
        super().setUp()
        self._tmpdir = tempfile.mkdtemp()
        self._override = override_settings(MEDIA_ROOT=self._tmpdir)
        self._override.enable()

        self.mahasiswa = User.objects.create_user(
            "mhs@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.profile = self.mahasiswa.mahasiswa_profile
        self.other_mahasiswa = User.objects.create_user(
            "mhs2@example.com", "SangatRahasia2026!", role="mahasiswa"
        )
        self.other_profile = self.other_mahasiswa.mahasiswa_profile

        self.company_user = User.objects.create_user(
            "hr@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.company = self.company_user.perusahaan_profile
        self.other_company_user = User.objects.create_user(
            "hr2@example.com", "SangatRahasia2026!", role="perusahaan"
        )
        self.other_company = self.other_company_user.perusahaan_profile

    def tearDown(self):
        self._override.disable()
        shutil.rmtree(self._tmpdir, ignore_errors=True)
        super().tearDown()

    def _upload(self, user, uploaded_file):
        self.client.force_login(user)
        return self.client.post(reverse("mahasiswa:cv_upload"), {"cv_file": uploaded_file})


class CvUploadTests(CvTestCase):
    def test_mahasiswa_can_upload_valid_pdf(self):
        response = self._upload(self.mahasiswa, make_pdf())
        self.assertRedirects(response, reverse("mahasiswa:profile"))

        self.profile.refresh_from_db()
        self.assertTrue(self.profile.cv_file)
        events = self.events("file_upload_success")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["resource"], "cv")
        self.assertGreater(events[0]["size_bytes"], 0)

    def test_uploaded_path_is_random_and_not_the_original_name(self):
        self._upload(self.mahasiswa, make_pdf(name="rahasia-diriku.pdf"))
        self.profile.refresh_from_db()
        self.assertTrue(self.profile.cv_file.name.startswith("cv/"))
        self.assertNotIn("rahasia-diriku", self.profile.cv_file.name)

    def test_non_pdf_extension_is_rejected(self):
        response = self._upload(
            self.mahasiswa, make_pdf(name="cv.txt", content_type="text/plain")
        )
        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.cv_file)
        rejected = self.events("file_upload_rejected")
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]["reason"], "bad_extension")

    def test_fake_pdf_signature_is_rejected(self):
        response = self._upload(
            self.mahasiswa,
            make_pdf(name="cv.pdf", content=b"#!/bin/sh\nrm -rf /\n"),
        )
        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.cv_file)
        rejected = self.events("file_upload_rejected")
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]["reason"], "bad_signature")

    def test_oversized_file_is_rejected(self):
        with override_settings(CV_MAX_BYTES=16):
            response = self._upload(self.mahasiswa, make_pdf(content=PDF_BYTES + b"x" * 64))
        self.assertEqual(response.status_code, 200)
        self.profile.refresh_from_db()
        self.assertFalse(self.profile.cv_file)
        rejected = self.events("file_upload_rejected")
        self.assertEqual(len(rejected), 1)
        self.assertEqual(rejected[0]["reason"], "too_large")

    def test_replacing_cv_removes_the_old_file(self):
        self._upload(self.mahasiswa, make_pdf())
        self.profile.refresh_from_db()
        old_name = self.profile.cv_file.name

        self._upload(self.mahasiswa, make_pdf(content=PDF_BYTES + b"second"))
        self.profile.refresh_from_db()
        self.assertNotEqual(self.profile.cv_file.name, old_name)
        self.assertFalse(self.profile.cv_file.storage.exists(old_name))

    def test_perusahaan_cannot_upload_cv(self):
        self.client.force_login(self.company_user)
        response = self.client.post(reverse("mahasiswa:cv_upload"), {"cv_file": make_pdf()})
        self.assertEqual(response.status_code, 403)

    def test_upload_form_renders_for_mahasiswa(self):
        self.client.force_login(self.mahasiswa)
        response = self.client.get(reverse("mahasiswa:cv_upload"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "enctype=\"multipart/form-data\"")


class CvDownloadTests(CvTestCase):
    def _upload_as(self, user, **kwargs):
        self._upload(user, make_pdf(**kwargs))

    def test_owner_can_download_own_cv(self):
        self._upload_as(self.mahasiswa)
        self.profile.refresh_from_db()

        response = self.client.get(
            reverse("mahasiswa:cv_download", args=[self.profile.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(len(self.events("cv_download")), 1)

    def test_download_requires_login(self):
        self.client.logout()
        response = self.client.get(
            reverse("mahasiswa:cv_download", args=[self.profile.pk])
        )
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_other_mahasiswa_cannot_download(self):
        self._upload_as(self.mahasiswa)
        self.client.force_login(self.other_mahasiswa)
        response = self.client.get(
            reverse("mahasiswa:cv_download", args=[self.profile.pk])
        )
        self.assertEqual(response.status_code, 403)
        denied = self.events("access_denied")
        self.assertTrue(denied)
        self.assertEqual(denied[0]["resource"], "cv")

    def test_company_without_application_cannot_download(self):
        self._upload_as(self.mahasiswa)
        self.client.force_login(self.company_user)
        response = self.client.get(
            reverse("mahasiswa:cv_download", args=[self.profile.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_company_with_application_can_download(self):
        self._upload_as(self.mahasiswa)
        lowongan = Lowongan.objects.create(
            perusahaan=self.company, judul="Magang", deskripsi="x"
        )
        Lamaran.objects.create(mahasiswa=self.profile, lowongan=lowongan)

        self.client.force_login(self.company_user)
        response = self.client.get(
            reverse("mahasiswa:cv_download", args=[self.profile.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")

    def test_company_with_only_foreign_application_cannot_download(self):
        self._upload_as(self.mahasiswa)
        foreign = Lowongan.objects.create(
            perusahaan=self.other_company, judul="Milik Lain", deskripsi="x"
        )
        Lamaran.objects.create(mahasiswa=self.profile, lowongan=foreign)

        self.client.force_login(self.company_user)
        response = self.client.get(
            reverse("mahasiswa:cv_download", args=[self.profile.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_missing_file_returns_404_for_owner(self):
        self.client.force_login(self.mahasiswa)
        response = self.client.get(
            reverse("mahasiswa:cv_download", args=[self.profile.pk])
        )
        self.assertEqual(response.status_code, 404)

    def test_owner_download_records_actor_role(self):
        self._upload_as(self.mahasiswa)
        self.profile.refresh_from_db()
        self.client.force_login(self.mahasiswa)
        self.client.get(reverse("mahasiswa:cv_download", args=[self.profile.pk]))
        event = self.events("cv_download")[0]
        self.assertEqual(event["actor_role"], "mahasiswa")
        self.assertEqual(event["owner_id"], self.profile.user_id)

    def test_superuser_download_records_actor_role(self):
        self._upload_as(self.mahasiswa)
        self.profile.refresh_from_db()
        admin = User.objects.create_superuser("admin@example.com", "SangatRahasia2026!")
        self.client.force_login(admin)
        response = self.client.get(
            reverse("mahasiswa:cv_download", args=[self.profile.pk])
        )
        self.assertEqual(response.status_code, 200)
        event = self.events("cv_download")[0]
        self.assertEqual(event["actor_role"], "superuser")
        self.assertEqual(event["user_id"], admin.pk)
