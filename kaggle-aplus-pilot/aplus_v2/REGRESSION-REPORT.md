# Regression report — A+ Kaggle package

## Hasil aktual 31 Desember 2026 · perbaikan audit v28

Pemeriksaan dilakukan pada `kaggle-aplus-pilot/aplus_v2`, tanpa training model aktual, inferensi aktual, ekstraksi fitur nyata, benchmark, eksekusi notebook, Kaggle, upload, atau pembacaan data uji.

| Pemeriksaan | Hasil |
|---|---|
| `test_safe.py` dan `test_regressions.py` | 52 lulus, 0 gagal, 0 dilewati |
| `python -m compileall -q aplus_v2` | Lulus |
| Schema config `main_pending` dan `e2_pretest` | Valid; manifest template kosong dan gerbang eksekusi tetap tertutup |
| CLI mode `main-experiment` | Tersedia; guard diuji dengan manifest hilang sebelum training |
| Runtime Kaggle dan notebook | Tidak dijalankan |

Perintah tes: `python -B -m unittest aplus_v2.tests.test_safe aplus_v2.tests.test_regressions`. Tiga tes menggunakan stub atau guard izin; tidak ada training model. Fixture D6 menghasilkan peringatan NumPy untuk piksel sintetis tanpa depth valid; sigma piksel itu tetap tercatat tidak tersedia.

Perubahan pada sesi ini:

- Kegagalan seleksi geometri hanya boleh dilewati jika ditandai `candidate_specific`. Kegagalan bersebab tak jelas menghentikan seleksi.
- Verifier cache menerima hilangnya artefak kandidat hanya saat status kandidat gagal; cache pilot lama tanpa metadata kandidat tetap kompatibel.
- Sampler produksi memilih aturan utama saat profil `main_pending` dan `scene_type` tersedia.
- Preflight utama mensyaratkan RGB dan metadata ukuran, socket, serta intrinsik tanpa membaca payload RGB.
- Preflight profil utama membatasi pemeriksaan metadata dan header ke baris development; baris test tidak disentuh.
- H05 menetapkan IoU/precision/F1 nol dan recall NA saat GT kosong tetapi prediksi positif; kondisi kosong-keduanya tetap NA.
- Seleksi ambang D2 memakai bilangan integer dan menolak set scene atau penyebut yang berbeda.
- Mode utama memakai Baseline-A mentah, Baseline-B PP, empat lipatan StratifiedGroupKFold lima fold, dan evaluasi test setelah seleksi serta refit development.
- Hasil test yang gagal dicatat tanpa seleksi ulang; bundle tidak berstatus `ready` jika ada kegagalan test.
- Profil E2 terpisah dan hanya untuk preflight. Packager utama mewajibkan split dan memasukkan RGB.
- Sampling menyimpan indeks fold terpilih dan fit final yang sama untuk M1–M4.
- C14 memberi status `ok`, `warning`, `unassessed`, atau `failed`; warning tidak menggugurkan kandidat dan batas tetap pending.
- D6 menyediakan geometri per prefix, kestabilan median, statistik σz kelas/tepi/interior, serta tiga SVG untuk kehilangan/stabilitas, distribusi σz, dan peta prefix.
- Konfigurasi utama memisahkan keluaran RQ1 dari empat kontras RQ2 dan mencatat C14 sebagai pending.
- Lipatan StratifiedGroupKFold hanya menerima rekaman `role=main`; validasi geometri menyimpan status evaluasi positif dan FPR negatif per kandidat.

Profil utama tetap belum siap dijalankan. Integrasi kode belum membuktikan hasil fit, evaluasi test, performa nyata, kompatibilitas Kaggle, atau integritas dataset lapangan.

## Arsip hasil 29 Desember 2026

Tanggal: 2026-12-29

## Ringkasan

Tiga masalah audit independen diperbaiki di paket yang sudah ada, `kaggle-aplus-pilot/aplus_v2`. Keputusan metodologi dan konfigurasi izin tidak berubah. Seluruh verifikasi menggunakan fixture sintetis, metadata, header NPY buatan, dan fungsi stub.

Pembaruan kode r4 juga menyelaraskan fitur `θ` dengan Bab II. Normal dihitung melalui regresi lokal `z=aX+bY+c`; eigenvalue lokal tetap dipakai untuk `κ`. Versi fitur dinaikkan agar cache yang dibuat dengan perhitungan PCA sebelumnya tidak digunakan ulang.

Perbandingan dengan paket r4.2 menambahkan pembulatan support lokal ke bilangan bulat sebelum membandingkan minimum 200 titik. Perubahan ini menjaga ambang inklusif pada semua jendela kandidat. Aturan seleksi 11A/11B dari paket tersebut tidak disalin karena keputusan metodologi kanonik masih terbuka.

## Perbaikan dan bukti

| Masalah | Sebelum | Perubahan | Tes regresi |
|---|---|---|---|
| Manifest ZIP tidak cocok dengan isi arsip | Member tersimpan di `sessions/<id>/...`, tetapi `manifest.csv` lama mempertahankan jalur lokal. Notebook mengandalkan template kode. | `tools/package_data.py`: fungsi `session_member` dan `build_plan` dipakai preview/tulis/verifikasi; ZIP menyimpan manifest baru di root, mengubah `path_rel`, mempertahankan metadata, menghilangkan baris excluded, dan menolak path/member tidak aman. `cli.py` dan notebook menerima manifest yang sama. | `test_data_zip_rewrites_manifest_and_preflight_uses_same_root`; `test_data_packager_negative_cases_are_specific`; `test_preflight_fails_for_missing_member_and_wrong_root`. |
| Refit bidang memetakan mask dengan reshape yang gagal | Titik valid diratakan, sementara reshape mengharapkan semua piksel, termasuk depth invalid. | `plane.fit_plane_aplus`: mask inlier setiap refit ditulis balik lewat indeks valid ke grid asli. Hitungan titik refit dan dukungan empat sisi memakai koordinat grid. Kandidat awal tetap periferal; refit global dapat memakai seluruh titik valid. | `test_plane_refit_maps_sparse_valid_points_back_to_original_grid`, dengan SOR/RANSAC/least-squares distub agar logika pemetaan produksi berjalan tanpa solver atau RANSAC nyata. |
| Resume lintas lokasi mengubah identitas; cache reuse dan inventaris fold bermasalah | Fingerprint tercampur path runtime; cabang reuse memakai referensi ID yang keliru; resume satu grup bisa mengabaikan fold sumber lain. | `manifest.py` dan `runner.py`: kontrak identitas logis berversi mengabaikan path runtime, memvalidasi metadata/hash/identitas fold, memakai `row['session_id']`, dan mengimpor semua fold pada resume sebelum menghitung completed/remaining. Sumber tetap read-only; cache dapat dipasang terpisah. | `test_runtime_paths_do_not_change_logical_fingerprints_but_science_does`; `test_source_checkpoint_relocation_cache_reuse_and_resume_inventory`; `test_resume_rejects_scientific_mismatch_and_old_identity_contract`; `test_complete_feature_cache_reuse_does_not_call_extractor`. |
| `θ` memakai normal PCA, berbeda dari Bab II | Eigenvector kovarians terkecil menggantikan normal dari regresi bidang `z=aX+bY+c`. | `features.compute_local_features` menghitung koefisien regresi dari momen kovarians dan sudut `arccos(abs(n_local·n_ref))`. Eigenvalue masih dipakai untuk `κ`. `FEATURES_VERSION` dinaikkan menjadi `aplus_v2-kaggle-r3`, lalu `r4.1` untuk koreksi support. | `test_theta_uses_local_z_regression_and_is_normal_orientation_invariant`; fixture membedakan hasil regresi dari PCA lebih dari 30° dan menguji orientasi normal terbalik. |
| Dukungan minimum titik dapat meleset akibat floating point | Hasil box filter dikalikan ukuran jendela dapat menyimpan `199.999...` untuk support sejati 200. | `features.compute_local_features` memakai `np.rint` sebelum perbandingan support; feature version dinaikkan menjadi `aplus_v2-kaggle-r4.1`. | `test_inclusive_minimum_points_with_exact_integer_support` memeriksa 199/200/201 titik pada jendela 21/31/41 px. |

## Hasil aktual

Perintah terpilih dari direktori `kaggle-aplus-pilot`:

```text
python -B -m unittest aplus_v2.tests.test_safe aplus_v2.tests.test_regressions
Ran 34 tests
OK
```

Hasil source lokal: **24 tes aman lama + 10 tes regresi = 34 lulus, 0 gagal, 0 dilewati**. ZIP r4 sebelumnya hanya memuat 33 tes sebelum koreksi support terbaru.

Fixture packager menghasilkan 45 anggota ZIP: manifest root dan 44 file allowlist untuk 11 sesi. Preflight dari root hasil ekstraksi menemukan 11/11 sesi dan 44/44 path. Tabel plan fixture berisi 11 grup proksi, 18 kandidat, dan 9 ambang baseline. Baris excluded tidak memerlukan file; file RGB tambahan tidak masuk ZIP; bytes manifest lokal tidak berubah.

Fixture bidang mencakup pusat invalid, beberapa invalid, tepi invalid, seluruh titik valid, NaN, dan seluruh titik invalid. Dua refit menggunakan hanya titik valid dan mendukung titik tengah valid kembali. Semua-invalid berhenti dengan status kandidat periferal kurang. Tes mengganti operasi berat dengan stub.

Fixture resume memindahkan lokasi manifest, output, checkpoint, dan cache melalui direktori sumber A, B, dan C. Fold selesai G1/G2 tetap terinventarisasi ketika G3 diminta; sumber tidak berubah. Cache lengkap dipakai ulang tanpa memanggil ekstraktor. Identitas lama ditolak. Tidak ada training atau komputasi model dalam tes.

Uji `θ` memakai grid sintetis anisotropik dengan derau kedalaman. Nilai produksi cocok dengan regresi kuadrat terkecil lokal, berbeda dari sudut PCA, dan tidak berubah ketika orientasi normal bidang acuan dibalik. Tes ini hanya menghitung fitur pada fixture buatan; tidak melatih atau memprediksi model.

Uji support memakai grid sintetis dengan tepat 199, 200, atau 201 titik valid di pusat. Hasil konsisten untuk jendela 21, 31, dan 41 piksel; support 200 tetap memenuhi batas inklusif.

## Perubahan berkas utama

- `tools/package_data.py`, `cli.py`, `manifest.py`, `plane.py`, `runner.py`, `config.py`, `features.py`, `pipeline.py`
- `tests/test_safe.py`, `tests/test_regressions.py`
- `notebooks/pilot_aplus.ipynb` serta salinan root `pilot_aplus.ipynb`
- `README-KAGGLE.md`, `CLOUD-INPUTS.md`, `KAGGLE-READINESS.md`

## Paket dan pemeriksaan ekstraksi

ZIP kode r4 sebelumnya memasukkan paket `aplus_v2`, notebook, konfigurasi aman, template, tes, dan dokumentasi. ZIP itu diekstrak terisolasi dan 33 tesnya lulus, tetapi belum memuat pembulatan support terbaru. Jangan unggah ZIP r4 sebagai salinan source lokal terkini. Dataset tetap terpisah dan kontrak input tidak berubah.

## Batas yang belum diuji

Runtime Kaggle, GPU, instalasi dependensi cloud, input data nyata, hasil eksperimen, training, inferensi, ekstraksi fitur nyata, benchmark, notebook run, serta unggahan tidak diuji. Jumlah aktivitas untuk semuanya **0**. Status paket: **Siap untuk pemeriksaan awal di Kaggle, eksekusi nyata belum diuji**.
