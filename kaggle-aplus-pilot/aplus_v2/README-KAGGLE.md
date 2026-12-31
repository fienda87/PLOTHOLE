# Menjalankan A+ di Kaggle

Paket ini memisahkan kode, data privat, dan hasil kerja. Notebook bawaan hanya memvalidasi konfigurasi, manifest, header NPY, serta rencana. Run All tidak membaca payload array, membuat fitur, melatih, memprediksi, atau mengunggah data.

## Struktur input

`DATA_ROOT` harus menunjuk folder yang berisi `manifest.csv` dan folder `sessions/`:

```text
DATA_ROOT/
├── manifest.csv
└── sessions/
    ├── L01/
    │   ├── depth_frames.npy
    │   ├── K.npy
    │   ├── labels_gt.npy
    │   └── meta.json
    └── ...
```

Paket utama harus dibuat terpisah dengan `tools/package_data.py --split development` atau `--split test`. Paket utama menyertakan `rgb.png`; paket pilot tetap menggunakan allowlist historis empat berkas.

Manifest Kaggle memakai `path_rel=sessions/<session_id>`. Semua tahap menerima manifest yang sama. CLI mendukung `--manifest`; tanpa override, manifest berasal dari konfigurasi. Notebook memilih `APLUS_MANIFEST`, atau `DATA_ROOT/manifest.csv` bila variabel itu kosong. Notebook tidak beralih diam-diam ke template lokal.

Untuk mengemas input lokal, `tools/package_data.py` memakai manifest Windows sebagai sumber, lalu menulis manifest baru di akar ZIP dengan jalur POSIX. Pratinjau dan arsip memakai pemetaan yang sama. Hanya empat file allowlist per sesi aktif dan manifest hasil yang dimasukkan. Baris `excluded` dihilangkan dan tidak memerlukan file.

## Pemeriksaan awal

1. Pasang data privat secara read-only dan letakkan kode di direktori kerja yang dapat diimpor.
2. Atur `APLUS_CODE_ROOT` ke direktori induk `aplus_v2/`, `APLUS_DATA_ROOT` ke root input di atas, dan `APLUS_WORK_ROOT` ke direktori tulis yang persisten.
3. Bila memakai manifest lain, atur `APLUS_MANIFEST` secara eksplisit. Untuk pemulihan, atur `APLUS_CHECKPOINT_SOURCE` dan bila cache fitur berada terpisah, `APLUS_FEATURE_CACHE_SOURCE`.
4. Notebook yang ada adalah notebook pilot historis. Sel notebook tidak menjalankan profil utama 5-fold; eksekutor v28 tersedia lewat CLI mode `main-experiment`.
5. Tinjau `config_ok`, `manifest_ok`, `inputs_ok`, `method_ready`, dan `protocol_ready` secara terpisah. Profil utama tetap terkunci sampai parameter §9.2 disahkan.

Preflight membaca header NPY serta metadata JSON, bukan isi array. Header yang lolos tidak membuktikan nilai kedalaman, kualitas label, ataupun registrasi RGB-kedalaman.

`main_pending` hanya memeriksa header dan metadata baris `development`; baris `test` tidak disentuh saat preflight dan seleksi. Adegan utama mensyaratkan `rgb.png` serta metadata ukuran, socket, dan intrinsik. Mode `main-experiment` membuka test setelah geometri, threshold, dan model dibekukan. Mode itu tetap terkunci oleh persetujuan §9.2 dan `allow_training=false`.

## Batas integrasi profil utama

Rencana `plan` memvalidasi kuota dan menghasilkan penugasan fold dari manifest utama. Eksekutor lima lipatan memilih 18 konfigurasi dari prediksi OOF, memilih ambang baseline/D2 dengan himpunan lubang tetap, melatih ulang pada development, lalu mengevaluasi test. Baseline-B dan 18 kondisi Raw/PP dilaporkan terpisah.

Contoh berikut mendokumentasikan alur pilot lama. Mode utama `main-experiment` memerlukan token tersendiri. Jangan jalankan perintah komputasi sebelum prasyarat metodologi disetujui; gerbang tetap terkunci bawaan.

1. `validate`, `plan`, lalu `preflight` dengan satu manifest yang sama.
2. `prepare-features` setelah izin persiapan fitur. Verifikasi feature cache lengkap sebelum fold.
3. `one-fold` untuk satu grup eksplisit. One-fold membutuhkan cache fitur lengkap.
4. `resume` untuk satu grup atau semua sisa. Resume menginventarisasi seluruh fold selesai dari sumber sebelum menghitung sisa.
5. `aggregate` setelah seluruh fold yang diwajibkan lengkap. Agregasi tidak melatih dan tidak menyebut hasil parsial sebagai lengkap.

```text
# DOKUMENTASI SAJA — perintah komputasi terkunci
python -m aplus_v2 validate --config <WORK_ROOT>/runtime-config.json --manifest <DATA_ROOT>/manifest.csv
python -m aplus_v2 plan --config <WORK_ROOT>/runtime-config.json --manifest <DATA_ROOT>/manifest.csv
python -m aplus_v2 preflight --config <WORK_ROOT>/runtime-config.json --manifest <DATA_ROOT>/manifest.csv
python -m aplus_v2 execute --config <WORK_ROOT>/runtime-config.json --manifest <DATA_ROOT>/manifest.csv --mode prepare-features --execute --confirm I_UNDERSTAND_FEATURE_EXTRACTION:pilot_diagnostic_session:RUN_ID
python -m aplus_v2 execute --config <WORK_ROOT>/runtime-config.json --manifest <DATA_ROOT>/manifest.csv --mode one-fold --group-id L01 --execute --confirm I_UNDERSTAND_ONE_FOLD_TRAINING:pilot_diagnostic_session:RUN_ID
python -m aplus_v2 execute --config <WORK_ROOT>/runtime-config.json --manifest <DATA_ROOT>/manifest.csv --mode resume --all-remaining --execute --confirm I_UNDERSTAND_RESUME_TRAINING:pilot_diagnostic_session:RUN_ID
python -m aplus_v2 execute --config <WORK_ROOT>/runtime-config.json --manifest <DATA_ROOT>/manifest.csv --mode aggregate --execute --confirm I_UNDERSTAND_AGGREGATION_ONLY:pilot_diagnostic_session:RUN_ID
```

## Resume lintas sesi

Fingerprint logis tidak mencakup lokasi absolut kode, data, manifest, output, scratch, checkpoint, atau feature cache. Perpindahan file yang sama tidak mengubah identitas; perubahan isi ilmiah, versi label, grup, seed, konfigurasi, kode, atau artefak tetap ditolak.

`checkpoint_source` menunjuk run lama read-only. `feature_cache_source` dapat menunjuk cache lama yang terpisah; bila kosong, pipeline memakai sumber checkpoint. Hasil fold terverifikasi disalin ke output tulis sebelum resume berantai. Bila hanya cache tersimpan yang tersedia, validasi membuktikan integritas artefak cache, bukan membaca ulang dan menghash payload sumber. Jika dataset disertakan kembali, pipeline membandingkan hash sumber dengan metadata cache saat eksekusi berizin.

Checkpoint fingerprint versi lama ditolak dengan alasan kontrak identitas tidak didukung karena kompatibilitasnya tidak dapat dibuktikan.

## Batas interpretasi

Pilot memakai 11 sesi sebagai proksi, bukan 11 lubang fisik terverifikasi. Hasil pilot tidak boleh dinamai LOHO fisik. Profil utama tetap memerlukan sekurangnya 20 lubang fisik unik terverifikasi; target rencana 30. Paket ini belum diuji pada runtime Kaggle dan belum menghasilkan hasil eksperimen.
