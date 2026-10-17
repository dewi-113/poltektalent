# Poltektalent

Platform untuk mahasiswa PBLRKS321 memamerkan CV/portofolio dan
mencari tempat magang. Aplikasi ini juga menjadi target yang dilindungi oleh
arsitektur SOC (WAF, IDS/IPS, Wazuh SIEM, SOAR), sehingga dirancang **aman
secara default** dan mencatat setiap kejadian keamanan dalam format JSON.

## Tech stack

- Python 3.12, Django 5.2
- MySQL 8 (driver `mysqlclient`) — SQLite dipakai untuk pengembangan lokal
- Gunicorn sebagai application server
- Docker + docker-compose (service `web`, `db`)
- Django Template + Bootstrap 5
- Konfigurasi sensitif melalui environment variable (`.env`)

## Fitur utama

- **Autentikasi berbasis email** dengan dua peran: `mahasiswa` dan `perusahaan`.
- **Profil mahasiswa** (NIM, prodi, semester, bio, skill, GitHub, LinkedIn) dan
  **profil perusahaan** (nama, bidang, lokasi, deskripsi, website).
- **Lowongan**: CRUD oleh perusahaan, halaman publik dengan pencarian
  (`?q=`), filter (`?bidang=`, `?lokasi=`, `?tersedia=1`) dan pengurutan
  (`?urutkan=terbaru|deadline|kuota`).
- **Lamaran**: mahasiswa melamar sekali per lowongan; perusahaan melihat pelamar
  dan mengubah status (`dikirim`/`diproses`/`diterima`/`ditolak`).
- **Dashboard per peran** dan pengalihan otomatis setelah login.
- **CV PDF aman**: validasi berlapis, penyimpanan privat, unduhan ter-otorisasi.
- **Observabilitas**: log keamanan JSON (siap Wazuh) + endpoint Prometheus `/metrics`.
- **Perlindungan**: django-axes (anti brute-force), header keamanan, anti-IDOR.

## Struktur proyek

```
config/            # settings (base/dev/prod), urls, wsgi, asgi
core/              # logging keamanan, middleware, metrics, healthz, seed_demo
accounts/          # custom User + autentikasi (Stage 2)
mahasiswa/         # profil mahasiswa + CV (Stage 3, 6)
perusahaan/        # profil perusahaan (Stage 3)
lowongan/          # lowongan & lamaran (Stage 3-5)
static/            # aset statis (CSS tema, favicon)
templates/         # template Django (Bootstrap 5)
docker/            # entrypoint.sh
```

## Menjalankan dengan Docker (produksi/like-produksi)

```bash
cp .env.example .env      # sesuaikan nilainya
docker compose up --build -d
docker compose exec web python manage.py createsuperuser
```

Aplikasi berjalan di `http://localhost:8000`.

## Menjalankan lokal tanpa Docker (pengembangan)

Prasyarat: Python 3.12+. Pengembangan default memakai SQLite sehingga MySQL
tidak wajib.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # opsional; set DB_ENGINE=sqlite
python manage.py migrate
python manage.py runserver
```

Untuk memakai MySQL lokal, set di `.env`:

```
DB_ENGINE=mysql
DB_HOST=127.0.0.1
DB_NAME=poltektalent
DB_USER=poltektalent
DB_PASSWORD=poltektalent
```

## Seed data (demo)

Mengisi database dengan data contoh (3 perusahaan, 5 mahasiswa, 6 lowongan,
6 lamaran) agar UI dan stack SOC punya data untuk diuji:

```bash
python manage.py seed_demo            # idempoten (aman dijalankan berulang)
python manage.py seed_demo --fresh    # hapus data demo lama lalu buat ulang
python manage.py seed_demo --superuser
```

Semua akun demo memakai domain `@demo.poltektalent.test` dengan kata sandi
`DemoPass2026!` (mis. `budi@demo.poltektalent.test`).

Command ini **menolak berjalan saat `DEBUG=False`** (proteksi agar akun demo
tidak bocor ke produksi). Gunakan `--force` hanya bila benar-benar disengaja.

## Endpoint

| Path       | Keterangan                                        |
| ---------- | ------------------------------------------------- |
| `/`        | Landing page (hero, statistik, lowongan terbaru)  |
| `/healthz` | Health check (HTTP 200 + status DB)               |
| `/auth/register/` | Registrasi (pilih role)                    |
| `/auth/login/` | Login (email + kata sandi)                     |
| `/auth/logout/` | Logout (POST)                              |
| `/auth/password/change/` | Ganti kata sandi                    |
| `/auth/dashboard/` | Router dashboard sesuai role                |
| `/mahasiswa/` | Dashboard mahasiswa (lamaran saya)             |
| `/mahasiswa/profil/` | Profil mahasiswa (role: mahasiswa)        |
| `/mahasiswa/profil/edit/` | Edit profil mahasiswa               |
| `/mahasiswa/profil/cv/` | Unggah/ganti CV PDF (POST, role: mahasiswa) |
| `/mahasiswa/<id>/cv/` | Unduh CV (pemilik atau perusahaan pelamar)  |
| `/perusahaan/` | Dashboard perusahaan (statistik & pelamar)     |
| `/perusahaan/profil/` | Profil perusahaan (role: perusahaan)     |
| `/perusahaan/profil/edit/` | Edit profil perusahaan             |
| `/lowongan/` | Daftar lowongan publik (+ `?q=&bidang=&lokasi=&urutkan=&tersedia=`) |
| `/lowongan/<id>/` | Detail lowongan publik                      |
| `/lowongan/<id>/lamar/` | Kirim lamaran (POST, role: mahasiswa)      |
| `/lowongan/kelola/` | Kelola lowongan (role: perusahaan)        |
| `/lowongan/kelola/baru/` | Buat lowongan                        |
| `/lowongan/kelola/<id>/edit/` | Edit lowongan (pemilik saja)      |
| `/lowongan/kelola/<id>/hapus/` | Hapus lowongan (pemilik saja)    |
| `/lowongan/kelola/<id>/pelamar/` | Daftar pelamar (pemilik saja)   |
| `/lowongan/kelola/pelamar/<id>/` | Detail pelamar (pemilik saja)  |
| `/lowongan/kelola/pelamar/<id>/status/` | Ubah status lamaran (POST) |
| `/tentang/` | Halaman tentang platform & tim                |
| `/faq/` | Pertanyaan umum                                  |
| `/syarat-ketentuan/` | Syarat & ketentuan                    |
| `/kebijakan-privasi/` | Kebijakan privasi                    |
| `/robots.txt` | Aturan crawler + tautan sitemap               |
| `/sitemap.xml` | Sitemap XML (halaman publik + lowongan)      |
| `/metrics` | Prometheus metrics (opsional token)               |
| `/<DJANGO_ADMIN_PATH>/` | Django admin (path non-default)       |

## Autentikasi & perlindungan login

- Custom user model dengan **email sebagai username**, field `role` = `mahasiswa`/`perusahaan`.
- Validasi kata sandi kuat (minimum 10 karakter) dari validators bawaan Django.
- Pembatasan percobaan login gagal memakai **django-axes**: `AXES_FAILURE_LIMIT`
  (default 5) gagal → akun/IP terkunci selama `AXES_COOLOFF_TIME_HOURS`
  (default 1 jam), balasan HTTP 429.
- Pesan error login bersifat generik sehingga tidak membocorkan apakah email
  terdaftar (anti-enumerasi akun).
- Resolusi IP untuk axes memakai resolver yang sadar proxy (`get_client_ip`).

## Otorisasi (anti-IDOR)

Akses dikontrol di level objek, bukan hanya role. Decorator `role_required`,
`mahasiswa_required`, dan `perusahaan_required` menjaga akses peran; setiap
upaya mengakses objek milik pihak lain (mis. mengelola lowongan atau melihat
lamaran milik perusahaan lain) ditolak dengan **HTTP 403** dan dicatat sebagai
event `access_denied` lengkap dengan `resource`/`resource_id`.

## Model data

- `accounts.User` — email sebagai username, `role` (`mahasiswa`/`perusahaan`).
- `mahasiswa.MahasiswaProfile` — OneToOne ke User: nama, NIM, prodi, semester,
  bio, skill, GitHub, LinkedIn, `cv_file` (PDF, disimpan di direktori privat).
- `perusahaan.PerusahaanProfile` — OneToOne ke User: nama, bidang, lokasi,
  deskripsi, website.
- `lowongan.Lowongan` — FK ke PerusahaanProfile: judul, bidang, deskripsi,
  requirement, lokasi, kuota, deadline, status aktif.
- `lowongan.Lamaran` — FK ke MahasiswaProfile & Lowongan, `status`
  (`dikirim`/`diproses`/`diterima`/`ditolak`), `catatan`, timestamps. Satu
  mahasiswa hanya bisa melamar sekali per lowongan (`UniqueConstraint`).
- Profil dibuat otomatis lewat signal `post_save` saat user ber-role terkait dibuat.

## Penanganan berkas (CV) yang aman

- **Validasi berlapis**: ukuran maksimal (`CV_MAX_BYTES`, default 2 MB), ekstensi
  wajib `.pdf`, serta pemeriksaan *magic bytes* (`%PDF`) agar berkas yang di-rename
  tidak lolos. `Content-Type` yang dikirim klien juga diperiksa (tapi tidak dipercaya).
- **Penyimpanan privat**: nama berkas asli dibuang dan diganti UUID acak
  (`cv/<uuid>.pdf`); file disimpan di luar `STATIC` dan tidak pernah dilayani
  lewat URL publik (`FILE_UPLOAD_PERMISSIONS = 0o600`).
- **Unduhan ter-otorisasi**: `/mahasiswa/<id>/cv/` hanya bisa diakses oleh pemilik,
  superuser, atau perusahaan yang menerima lamaran mahasiswa tsb untuk lowongan
  miliknya (anti-IDOR, gagal → 403 + event `access_denied`). Respons memakai
  `Content-Disposition: attachment` dan `X-Content-Type-Options: nosniff`.
- **Audit**: `file_upload_success`, `file_upload_rejected` (dengan `reason`:
  `too_large`/`bad_extension`/`bad_signature`/...), dan `cv_download`.

## Logging keamanan

Semua kejadian ditulis lewat helper terpusat `core/security_logger.py` dalam
format JSON, satu event per baris, ke `LOG_DIR/app.log` dan juga ke stdout.
Setiap baris berisi minimal: `timestamp`, `event`, `level`, `user_id`, `email`,
`role`, `ip`, `path`, `method`, `user_agent`. IP menghormati header
`X-Forwarded-For` hanya bila `TRUST_PROXY_HEADERS=True` (di belakang proxy/WAF).

Contoh:

```json
{"user_id": null, "email": "budi@example.com", "role": null, "ip": "10.0.0.5", "path": "/auth/login", "method": "POST", "user_agent": "curl/8", "timestamp": "2026-10-17T04:12:33.121Z", "event": "login_failed", "level": "warning", "reason": "bad_credentials"}
```

Event yang dicatat: `login_success`, `login_failed`, `logout`, `account_locked`,
`register_success`, `password_changed`, `file_upload_success`,
`file_upload_rejected`, `cv_download`, `access_denied`, `lowongan_created`,
`lowongan_updated`, `lowongan_deleted`, `lamaran_submitted`, `lamaran_status_changed`.

## Observabilitas & metrics

- **Health check** `/healthz` mengembalikan 200 (`{"status":"ok"}`) bila DB
  menjawab, atau 503 bila gagal.
- **Prometheus** `/metrics` (via `django-prometheus`) mengekspos metrik HTTP,
  proses, dan gauge domain `poltektalent_users_total{role}`,
  `poltektalent_lowongan_total{status}`, `poltektalent_lamaran_total{status}`.
- Bila `METRICS_TOKEN` diisi, akses harus menyertakan
  `Authorization: Bearer <token>` atau `?token=<token>`; selain itu ditolak
  **403** dan dicatat sebagai `access_denied`.

## Pengujian

```bash
python manage.py test              # seluruh test suite
python manage.py check             # pemeriksaan Django
python manage.py check --deploy    # dengan DJANGO_SETTINGS_MODULE=config.settings.prod
```

Cakupan: autentikasi & lockout, otorisasi per peran, anti-IDOR (lamaran & CV),
validasi/penolakan upload CV, unduhan ter-otorisasi, landing page, metrics,
halaman statis (tentang/FAQ/legal), robots/sitemap, halaman error kustom, dan
command `seed_demo`.

## Tooling pengembangan

Tersedia shortcut lewat `Makefile`, lint dengan `ruff`, hook `pre-commit`, dan CI.

```bash
make install-dev      # pasang dependensi runtime + dev (ruff, coverage)
make run              # jalankan server pengembangan
make test             # jalankan test suite
make test-cov         # test + laporan coverage
make lint             # cek gaya kode (ruff)
make fmt              # perbaiki otomatis (ruff --fix)
make docker-up        # jalankan stack docker-compose
```

- **Lint**: konfigurasi `ruff` ada di `pyproject.toml` (`ruff check .`).
- **Pre-commit**: `pip install pre-commit && pre-commit install`.
- **CI**: `.github/workflows/ci.yml` menjalankan lint, `manage.py check`, dan test
  suite pada setiap push/PR.
- **Editor**: aturan format ada di `.editorconfig`.

## Variabel lingkungan penting

| Variabel | Keterangan |
| -------- | ---------- |
| `DJANGO_SECRET_KEY` | Wajib di produksi (di dev ada fallback). |
| `DJANGO_DEBUG` | `False` di produksi. |
| `DJANGO_ALLOWED_HOSTS` | Daftar host (dipisah koma). |
| `DB_ENGINE` | `mysql` (produksi) atau `sqlite` (lokal). |
| `DB_*` | Kredensial MySQL (`NAME`/`USER`/`PASSWORD`/`HOST`/`PORT`). |
| `TRUST_PROXY_HEADERS` | Percaya `X-Forwarded-*` (di belakang proxy/WAF). |
| `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT`, `SECURE_HSTS_*` | Proteksi TLS. |
| `LOG_DIR`, `SECURITY_LOG_LEVEL` | Lokasi dan level log. |
| `PRIVATE_MEDIA_ROOT`, `CV_MAX_BYTES` | Penyimpanan CV dan ukuran maksimum. |
| `METRICS_TOKEN` | Token opsional untuk `/metrics`. |

Lihat `.env.example` untuk daftar lengkap.

## Status pengembangan

- [x] Stage 1 — Setup proyek, Docker, MySQL, settings, struktur app, logging
- [x] Stage 2 — Custom User, autentikasi, role, logging auth, batas login gagal
- [x] Stage 3 — Model data + profil mahasiswa & perusahaan
- [x] Stage 4 — CRUD lowongan + halaman publik + search/filter
- [x] Stage 5 — Lamaran + dashboard + authorization (anti-IDOR)
- [x] Stage 6 — Upload & unduh CV aman + logging file
- [x] Stage 7 — UI polish (Bootstrap, landing page)
- [x] Stage 8 — Seed data, healthz, metrics, test dasar, README final
- [x] Stage 9 — Redesign UI + tema gelap, logo PBLRKS321, halaman statis
  (tentang/FAQ/legal), SEO (robots/sitemap/meta), error kustom, tooling (ruff, CI)
