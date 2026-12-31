# Status Implementasi A+ Kaggle

Status implementasi per 31-12-2026: **eksekutor utama v28 sudah terintegrasi, tetapi belum diuji dengan data atau training dan tetap terkunci**. Source tetap di `kaggle-aplus-pilot/aplus_v2`; tidak dibuat direktori proyek duplikat. Keputusan metodologi dan gerbang izin tidak diubah.

## Cakupan implementasi

- CLI menyediakan `validate`, `plan`, dan preflight header dengan manifest yang sama; `--manifest` dapat dipakai eksplisit.
- Notebook hanya memuat impor, konfigurasi, validate, plan, dan preflight. `runtime-config.json` ditulis ke WORK_ROOT persisten. Input data dapat read-only dan root kode dapat berbeda dari working directory.
- Pipeline nested group-LOO tersedia untuk profil lama. Mode `main-experiment` menjalankan seleksi 18 konfigurasi pada StratifiedGroupKFold lima lipatan, threshold OOF, refit development, evaluasi test setelah keputusan dibekukan, dan ekspor bundle.
- Perencana utama memeriksa kuota 42/28 dan 18/12 serta pemisahan ruas, lalu dapat menulis `assignments.csv` baru ke run output. Fold hanya memakai development.
- Seleksi 11A/11B, ambang baseline/D2, H05, post-processing, dan bundle tersambung ke eksekutor utama. Sampling menyimpan indeks M1–M4 bersama. Bootstrap tetap fungsi pendukung dan tidak dijalankan.
- Audit D6 mendukung geometri per prefix, kestabilan median, statistik σz kelas/tepi/interior, serta tiga keluaran SVG. Tidak ada audit data pilot nyata pada revisi ini.
- Profil `e2_pretest` terpisah dan menolak semua mode ekstraksi atau training.
- Parameter §9.2 belum disahkan. `main_pending` tetap terkunci walaupun rencana lipatan dapat diuji dengan fixture.
- Resume memisahkan identitas logis dari lokasi runtime, memverifikasi fold dan cache, menginventarisasi seluruh fold selesai, serta mendukung pemasangan cache fitur terpisah.
- Packager pilot mempertahankan empat file per sesi. Packager utama mewajibkan split development/test, menambahkan `rgb.png`, dan tetap membuat manifest ZIP terpisah.
- Refit bidang mengembalikan mask inlier melalui koordinat piksel valid dan menghitung dukungan per sisi pada grid asli.
- `θ` kini memakai normal dari regresi lokal `z=aX+bY+c`, sesuai Bab II. Eigenvalue PCA tetap dipakai untuk `κ`.
- Dukungan titik dihitung sebagai bilangan integer setelah box filter; batas minimum 200 stabil untuk jendela 21, 31, dan 41 piksel.
- Versi fitur kini `aplus_v2-kaggle-r4.1`; cache r3 atau sebelumnya tidak dapat dipakai ulang.

## Verifikasi aman terbaru

- **52 tes lulus**, termasuk penjagaan izin dan controller uji dengan dependency stub. Tidak ada optimizer model atau solver bidang nyata yang dijalankan.
- `python -B -m compileall -q aplus_v2` lulus.
- Pemeriksaan AST statis: 26 modul Python; notebook valid JSON dengan 7 sel. Notebook tidak dijalankan.
- Packager fixture: 11 sesi, 44 file sesi, 1 manifest, 45 anggota total; 18 kandidat dan 9 ambang baseline. Seluruh path hasil cocok dan manifest sumber tidak berubah.
- ZIP kode r4 yang sudah ada belum memuat pembulatan support terbaru; jangan gunakan untuk mengunggah kode lokal terkini.

Rincian akar masalah, perbaikan, nama tes dan batas bukti tercantum pada `REGRESSION-REPORT.md`. Gerbang metodologi dan batas Kaggle dirinci pada `KAGGLE-READINESS.md`.

## Belum diuji

Runtime Kaggle, GPU, pemasangan input cloud, training/solver, inferensi, ekstraksi fitur nyata, benchmark, pembuatan cache nyata, eksekusi notebook, dan unggahan: semuanya **0**. Tes menggunakan fixture sintetis dan header NPY buatan. Eksekutor lima lipatan sudah terintegrasi, tetapi kelayakan runtime dan hasil ilmiahnya belum diverifikasi.
