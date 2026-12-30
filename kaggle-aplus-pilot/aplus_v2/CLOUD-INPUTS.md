# Kontrak Input Lokal dan Kaggle

Mode aman membaca manifest, header NPY, dan metadata JSON. Isi array dibaca hanya pada jalur persiapan fitur yang kelak memerlukan izin eksplisit.

## Struktur root data

`DATA_ROOT` menunjuk direktori induk manifest dan sesi, bukan direktori `sessions/`:

```text
DATA_ROOT/
├── manifest.csv
└── sessions/<session_id>/
    ├── depth_frames.npy
    ├── K.npy
    ├── labels_gt.npy
    └── meta.json
```

`path_rel` relatif terhadap `DATA_ROOT`, dengan bentuk `sessions/<session_id>`. Manifest ZIP dibangun dari manifest lokal melalui satu pemetaan bersama untuk preview dan pembuatan. Manifest lokal tidak ditimpa. Baris `excluded` dihilangkan secara eksplisit; metadata semua sesi aktif dipertahankan. ID atau anggota ZIP duplikat, path absolut, traversal, path keluar root, file hilang, dan file di luar allowlist ditolak.

## Berkas per sesi

| Berkas | Kontrak | Pemeriksaan aman |
|---|---|---|
| `depth_frames.npy` | `(T,720,1280)`, kedalaman sesuai satuan manifest | Header, tipe, dimensi, T aktual |
| `K.npy` | Matriks intrinsik numerik `(3,3)` | Header; isi saat proses berizin |
| `labels_gt.npy` | Masker biner `(720,1280)` pada grid kedalaman | Header; isi saat proses berizin |
| `meta.json` | Metadata akuisisi yang tersedia | JSON, T, ukuran, dan parameter K bila tercatat |

RGB tidak dibutuhkan oleh pipeline fitur. Kesamaan resolusi tidak membuktikan registrasi RGB-kedalaman. Label harus sudah berada pada grid kedalaman yang dinyatakan dan registrasinya perlu diverifikasi terpisah.

`depth_median.npy` tidak diwajibkan karena median dihitung dari stack. `depth_std.npy` bukan sumber `σz`; pipeline menghitung simpangan baku populasi (`ddof=0`) dari pembacaan valid dengan dukungan `max(3, ceil(T/2))`.

## Sesi pilot dan manifest

Manifest contoh mencatat 11 sesi pilot: L01/L02 masing-masing 30 bingkai, sedangkan sembilan sesi lain masing-masing 27. Identitas fisik belum terverifikasi sehingga unit pilot adalah proksi sesi. Kolom metadata termasuk `session_id`, `physical_hole_id`, `identity_verified`, `role`, `primary_session`, `unit`, `path_rel`, `frames_actual`, `depth_unit`, `label_version`, dan `calibration_source`.

Config pilot memuat nilai sementara dari dokumentasi akuisisi: margin kiri/kanan 250/200 px, atas/bawah 0 px, kotak median x=250–1079/y=120–600, pita −0,20/+0,15 m, dan kedalaman awal 0,05–3,0 m. Nilai itu bukan penetapan final studi utama.

## Pemilihan manifest

CLI `validate`, `plan`, `preflight`, dan `execute` menerima `--manifest`. Semua tahap memakai override yang sama bila diberikan. Tanpa override, manifest konfigurasi dipakai. Notebook memakai `APLUS_MANIFEST` secara eksplisit atau `DATA_ROOT/manifest.csv`; kesalahan input tidak memicu fallback ke template Windows.

Untuk input lokal, pilih template lama secara eksplisit melalui `--manifest <PATH_TEMPLATE>`. Untuk input Kaggle, gunakan manifest yang berada di `DATA_ROOT`.

## Paket data lokal

Preview bawaan tidak membuat ZIP:

```text
python -m aplus_v2.tools.package_data --data-root <DATA_ROOT> --manifest <MANIFEST>
```

Pembuatan arsip memerlukan `--create-archive --output <PATH>`. Arsip mencakup empat file allowlist per sesi aktif dan manifest hasil pada akar ZIP. Dengan 11 sesi aktif, struktur memuat 44 file sesi dan satu manifest. Pengujian pembuatan ZIP dalam laporan regresi hanya menggunakan fixture sintetis.

## Batas pemeriksaan

Preflight tidak membaca payload dan tidak membuktikan rentang nilai kedalaman, kesesuaian nilai K, isi masker, anotasi, atau registrasi fisik. Pada eksekusi berizin, pipeline memeriksa nilai, menghitung hash sumber dan mencocokkannya dengan metadata cache. Pemeriksaan cache tanpa dataset hanya membuktikan integritas artefak tersimpan; ia tidak membuktikan ulang isi sumber.
