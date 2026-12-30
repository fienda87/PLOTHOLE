# Status Implementasi A+ Kaggle

Status implementasi per 31-12-2026: **profil pilot tersedia; pipeline eksperimen utama belum siap dieksekusi**. Source tetap di `kaggle-aplus-pilot/aplus_v2`; tidak dibuat direktori proyek duplikat. Keputusan metodologi dan gerbang izin tidak diubah.

## Cakupan implementasi

- CLI menyediakan `validate`, `plan`, dan preflight header dengan manifest yang sama; `--manifest` dapat dipakai eksplisit.
- Notebook hanya memuat impor, konfigurasi, validate, plan, dan preflight. `runtime-config.json` ditulis ke WORK_ROOT persisten. Input data dapat read-only dan root kode dapat berbeda dari working directory.
- Pipeline nested group-LOO tersedia untuk profil lama. Eksekutor utama StratifiedGroupKFold lima lipatan belum terintegrasi; mode `main_pending` berhenti aman sebelum manifest dibaca.
- Perencana utama memeriksa kuota 42/28 dan 18/12 serta pemisahan ruas, lalu dapat menulis `assignments.csv` baru ke run output. Fold hanya memakai development.
- Helper utama untuk sampling, seleksi 11A/11B, ambang baseline/D2, H05, bootstrap, D6, post-processing, dan bundle sudah tersedia. Belum semuanya terhubung ke eksekutor utama.
- Parameter §9.2 belum disahkan. `main_pending` tetap terkunci walaupun rencana lipatan dapat diuji dengan fixture.
- Resume memisahkan identitas logis dari lokasi runtime, memverifikasi fold dan cache, menginventarisasi seluruh fold selesai, serta mendukung pemasangan cache fitur terpisah.
- Packager membuat manifest root baru dengan `path_rel=sessions/<session_id>` serta allowlist empat file per sesi. Manifest lokal tidak ditimpa.
- Refit bidang mengembalikan mask inlier melalui koordinat piksel valid dan menghitung dukungan per sisi pada grid asli.
- `θ` kini memakai normal dari regresi lokal `z=aX+bY+c`, sesuai Bab II. Eigenvalue PCA tetap dipakai untuk `κ`.
- Dukungan titik dihitung sebagai bilangan integer setelah box filter; batas minimum 200 stabil untuk jendela 21, 31, dan 41 piksel.
- Versi fitur kini `aplus_v2-kaggle-r4.1`; cache r3 atau sebelumnya tidak dapat dipakai ulang.

## Verifikasi aman terbaru

- Tes aman lama: **24 lulus**.
- Tes regresi: **10 lulus**, termasuk normal regresi dan dukungan 199/200/201 titik.
- Pemeriksaan aman pada 31-12-2026: lihat hasil aktual terbaru di `REGRESSION-REPORT.md`; tes yang memanggil fit atau refit tidak termasuk.
- Pemeriksaan AST statis: 26 modul Python; notebook valid JSON dengan 7 sel. Notebook tidak dijalankan.
- Packager fixture: 11 sesi, 44 file sesi, 1 manifest, 45 anggota total; 18 kandidat dan 9 ambang baseline. Seluruh path hasil cocok dan manifest sumber tidak berubah.
- ZIP kode r4 yang sudah ada belum memuat pembulatan support terbaru; jangan gunakan untuk mengunggah kode lokal terkini.

Rincian akar masalah, perbaikan, nama tes dan batas bukti tercantum pada `REGRESSION-REPORT.md`. Gerbang metodologi dan batas Kaggle dirinci pada `KAGGLE-READINESS.md`.

## Belum diuji

Runtime Kaggle, GPU, pemasangan input cloud, training/solver, inferensi, ekstraksi fitur nyata, benchmark, pembuatan cache nyata, eksekusi notebook, dan unggahan: semuanya **0**. Tes menggunakan fixture sintetis dan header NPY buatan. Pipeline utama perlu eksekutor 5-fold sebelum siap.
