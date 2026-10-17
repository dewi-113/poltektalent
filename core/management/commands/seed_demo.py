"""Populate the database with realistic demo data (development only).

Creates companies, students, vacancies and applications so the UI and the SOC
stack have something meaningful to look at. The command is **idempotent**: it
uses ``get_or_create`` keyed on email, so running it twice does not duplicate
rows. Use ``--fresh`` to first delete previously seeded demo accounts.

Every seeded account lives under ``@demo.poltektalent.test`` and shares the same
throwaway password. NEVER run this against production data.
"""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

User = get_user_model()

DEMO_DOMAIN = "demo.poltektalent.test"
DEMO_PASSWORD = "DemoPass2026!"

COMPANIES = [
    {
        "email": "hr.cyber@demo.poltektalent.test",
        "nama": "Batam Cyber Defense",
        "bidang": "Keamanan Siber",
        "lokasi": "Batam",
        "deskripsi": "Tim blue team yang fokus pada monitoring dan respons insiden.",
        "website": "https://example.com/cyber",
    },
    {
        "email": "hr.data@demo.poltektalent.test",
        "nama": "Nusantara Data Labs",
        "bidang": "Data & AI",
        "lokasi": "Jakarta",
        "deskripsi": "Perusahaan analitik data dan pengembangan model machine learning.",
        "website": "https://example.com/data",
    },
    {
        "email": "hr.software@demo.poltektalent.test",
        "nama": "Polibatam Techno",
        "bidang": "Rekayasa Perangkat Lunak",
        "lokasi": "Batam",
        "deskripsi": "Pengembangan aplikasi web dan mobile untuk industri manufaktur.",
        "website": "https://example.com/software",
    },
]

STUDENTS = [
    {"email": "budi@demo.poltektalent.test", "nama": "Budi Santoso", "nim": "31201001",
     "prodi": "Teknik Informatika", "semester": 5,
     "skill": "Python, Django, Linux", "github_url": "https://github.com/budi"},
    {"email": "siti@demo.poltektalent.test", "nama": "Siti Aminah", "nim": "31201002",
     "prodi": "Teknik Informatika", "semester": 4,
     "skill": "React, Node.js, SQL", "github_url": "https://github.com/siti"},
    {"email": "andi@demo.poltektalent.test", "nama": "Andi Pratama", "nim": "31201003",
     "prodi": "Sistem Informasi", "semester": 6,
     "skill": "Pentest, Burp Suite, Wireshark", "github_url": "https://github.com/andi"},
    {"email": "dewi@demo.poltektalent.test", "nama": "Dewi Lestari", "nim": "31201004",
     "prodi": "Teknik Komputer", "semester": 4,
     "skill": "Networking, Cisco, SIEM"},
    {"email": "reza@demo.poltektalent.test", "nama": "Reza Maulana", "nim": "31201005",
     "prodi": "Teknik Informatika", "semester": 7,
     "skill": "Docker, Kubernetes, Go", "github_url": "https://github.com/reza"},
]

LOWONGAN = [
    {"company": "hr.cyber@demo.poltektalent.test", "judul": "Magang SOC Analyst",
     "bidang": "Keamanan Siber", "lokasi": "Batam", "kuota": 2, "days": 30,
     "deskripsi": "Monitoring alert pada SIEM dan triase awal insiden keamanan.",
     "requirement": "Dasar jaringan, Linux, dan konsep keamanan."},
    {"company": "hr.cyber@demo.poltektalent.test", "judul": "Magang Penetration Tester",
     "bidang": "Keamanan Siber", "lokasi": "Batam", "kuota": 1, "days": 21,
     "deskripsi": "Melakukan pengujian penetrasi pada aplikasi web internal.",
     "requirement": "Pemahaman OWASP Top 10 dan tools pentest."},
    {"company": "hr.data@demo.poltektalent.test", "judul": "Magang Data Engineer",
     "bidang": "Data & AI", "lokasi": "Jakarta", "kuota": 2, "days": 45,
     "deskripsi": "Membangun pipeline data untuk kebutuhan analitik.",
     "requirement": "SQL, Python, dasar ETL."},
    {"company": "hr.data@demo.poltektalent.test", "judul": "Magang Machine Learning",
     "bidang": "Data & AI", "lokasi": "Jakarta", "kuota": 1, "days": 40,
     "deskripsi": "Eksperimen model klasifikasi dan evaluasinya.",
     "requirement": "Statistika, scikit-learn."},
    {"company": "hr.software@demo.poltektalent.test", "judul": "Magang Backend Developer",
     "bidang": "Rekayasa Perangkat Lunak", "lokasi": "Batam", "kuota": 3, "days": 25,
     "deskripsi": "Mengembangkan REST API dengan Django dan PostgreSQL.",
     "requirement": "Python, Django, Git."},
    {"company": "hr.software@demo.poltektalent.test", "judul": "Magang Frontend Developer",
     "bidang": "Rekayasa Perangkat Lunak", "lokasi": "Remote", "kuota": 2, "days": 35,
     "deskripsi": "Membangun antarmuka aplikasi dengan React.",
     "requirement": "HTML, CSS, JavaScript, React."},
]

# (student email, vacancy title, status)
LAMARAN = [
    ("budi@demo.poltektalent.test", "Magang SOC Analyst", "diproses"),
    ("budi@demo.poltektalent.test", "Magang Backend Developer", "dikirim"),
    ("andi@demo.poltektalent.test", "Magang Penetration Tester", "diterima"),
    ("siti@demo.poltektalent.test", "Magang Frontend Developer", "dikirim"),
    ("reza@demo.poltektalent.test", "Magang Data Engineer", "ditolak"),
    ("dewi@demo.poltektalent.test", "Magang SOC Analyst", "dikirim"),
]


class Command(BaseCommand):
    help = "Buat data demo (perusahaan, mahasiswa, lowongan, lamaran)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--fresh",
            action="store_true",
            help="Hapus data demo lama (akun @demo.poltektalent.test) lalu buat ulang.",
        )
        parser.add_argument(
            "--superuser",
            action="store_true",
            help="Ikut membuat akun superuser demo (admin@demo.poltektalent.test).",
        )
        parser.add_argument(
            "--force",
            action="store_true",
            help="Izinkan seed_demo berjalan meski DEBUG=False (hanya jika benar-benar tahu risikonya).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        from django.conf import settings

        force = options.get("force")
        if not settings.DEBUG and not force:
            self.stderr.write(
                self.style.ERROR(
                    "Menolak menjalankan seed_demo saat DEBUG=False. "
                    "Tambahkan --force untuk tetap menjalankan di produksi (berbahaya)."
                )
            )
            return

        if options["fresh"]:
            deleted, _ = User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}").delete()
            self.stdout.write(self.style.WARNING(f"Data demo lama dihapus ({deleted} objek)."))

        from lowongan.models import Lamaran, Lowongan

        companies = self._seed_companies()
        students = self._seed_students()

        self._seed_lowongan(Lowongan, companies)
        self._seed_lamaran(Lamaran, Lowongan, students)

        if options["superuser"]:
            self._seed_superuser()

        summary = (
            f"Seed selesai: {len(companies)} perusahaan, {len(students)} mahasiswa, "
            f"{Lowongan.objects.filter(perusahaan__user__email__endswith='@' + DEMO_DOMAIN).count()} lowongan, "
            f"{Lamaran.objects.filter(mahasiswa__user__email__endswith='@' + DEMO_DOMAIN).count()} lamaran."
        )
        self.stdout.write(self.style.SUCCESS(summary))
        self.stdout.write(
            f"Kata sandi semua akun demo: {self.style.NOTICE(DEMO_PASSWORD)}"
        )

    # -- helpers ------------------------------------------------------------
    def _seed_companies(self):
        from perusahaan.models import PerusahaanProfile

        companies = {}
        for data in COMPANIES:
            user, created = User.objects.get_or_create(
                email=data["email"], defaults={"role": "perusahaan"}
            )
            if created:
                user.role = "perusahaan"
                user.set_password(DEMO_PASSWORD)
                user.save()
            profile, _ = PerusahaanProfile.objects.get_or_create(user=user)
            profile.nama = data["nama"]
            profile.bidang = data["bidang"]
            profile.lokasi = data["lokasi"]
            profile.deskripsi = data["deskripsi"]
            profile.website = data["website"]
            profile.save()
            companies[data["email"]] = profile
        return companies

    def _seed_students(self):
        from mahasiswa.models import MahasiswaProfile

        students = {}
        for data in STUDENTS:
            user, created = User.objects.get_or_create(
                email=data["email"], defaults={"role": "mahasiswa"}
            )
            if created:
                user.role = "mahasiswa"
                user.set_password(DEMO_PASSWORD)
                user.save()
            profile, _ = MahasiswaProfile.objects.get_or_create(user=user)
            profile.nama = data["nama"]
            profile.nim = data["nim"]
            profile.prodi = data["prodi"]
            profile.semester = data["semester"]
            profile.skill = data["skill"]
            profile.github_url = data.get("github_url", "")
            profile.save()
            students[data["email"]] = profile
        return students

    def _seed_lowongan(self, Lowongan, companies):
        today = timezone.localdate()
        for data in LOWONGAN:
            Lowongan.objects.get_or_create(
                perusahaan=companies[data["company"]],
                judul=data["judul"],
                defaults={
                    "bidang": data["bidang"],
                    "deskripsi": data["deskripsi"],
                    "requirement": data["requirement"],
                    "lokasi": data["lokasi"],
                    "kuota": data["kuota"],
                    "deadline": today + timedelta(days=data["days"]),
                    "status_aktif": True,
                },
            )

    def _seed_lamaran(self, Lamaran, Lowongan, students):
        lowongan_by_title = {low.judul: low for low in Lowongan.objects.all()}
        for student_email, title, status in LAMARAN:
            lowongan = lowongan_by_title.get(title)
            if lowongan is None:
                continue
            Lamaran.objects.get_or_create(
                mahasiswa=students[student_email],
                lowongan=lowongan,
                defaults={"status": status},
            )

    def _seed_superuser(self):
        email = f"admin@{DEMO_DOMAIN}"
        if not User.objects.filter(email=email).exists():
            User.objects.create_superuser(email, DEMO_PASSWORD)
            self.stdout.write(self.style.WARNING(f"Superuser demo dibuat: {email}"))
        else:
            self.stdout.write(f"Superuser demo sudah ada: {email}")
