# Laporan Kesiapan Kaggle A+

## Pembaruan 31 Desember 2026 · revisi v28.1

Status: **eksekutor utama v28 sudah terintegrasi, tetapi eksperimen belum siap dijalankan**. Mode `main-experiment` memuat seleksi 18 geometri pada lima lipatan development, seleksi ambang OOF, fit akhir, evaluasi test tertunda, dan ekspor bundle. Gerbang izin, persetujuan prauji §9.2, serta `allow_training` tetap tertutup. Eksekutor ini tidak dijalankan dalam revisi ini.

Perubahan terkini pada paket aktif:

- Seleksi geometri mengabaikan hanya kegagalan yang ditandai khusus kandidat. Sebab yang belum jelas menghentikan seleksi.
- Verifikasi cache menerima artefak hilang hanya untuk kandidat berstatus gagal dan mempertahankan kompatibilitas cache pilot lama.
- Sampling utama memakai kuota proporsional untuk adegan positif dan uniform tanpa pengembalian untuk negatif saat pemanggil memberikan `scene_type`.
- Preflight utama hanya memeriksa baris development; baris test tidak disentuh. Pemeriksaan development meminta `rgb.png` dan metadata ukuran, socket serta intrinsik tanpa membaca payload RGB.
- Profil `e2_pretest` terpisah dan hanya mengizinkan validasi, perencanaan, dan preflight.
- H05 membedakan skor nol dari metrik NA. Seleksi D2 memakai threshold integer dan menolak penyebut yang berbeda.
- D6 menerima dukungan geometri per prefix, kestabilan median kedalaman, statistik σz menurut kelas dan tepi/interior, serta tiga keluaran SVG.
- Packager utama mensyaratkan split development/test, menyertakan `rgb.png`, dan hanya menulis split terpilih.
- Sampling utama menyimpan indeks yang sama untuk M1–M4 pada fold terpilih serta fit akhir.
- Bundle menolak nilai ambang sensitivitas nonnumerik tanpa exception lepas.
- Tes terpilih murni dan pemeriksaan statis lulus; tes fit, controller yang memanggil stub fit, dan refit bidang sengaja tidak dijalankan.

Notebook tetap notebook pilot historis dan belum mengendalikan mode utama. Runtime Kaggle, training, inferensi, ekstraksi fitur nyata, dan isi test tidak diuji. Hasil terbaru dicatat dalam `REGRESSION-REPORT.md`.

## Arsip status dan hasil 29 Desember 2026

Tanggal laporan historis: 2026-12-29. Status yang tercatat saat itu: **Siap untuk pemeriksaan awal di Kaggle, eksekusi nyata belum diuji.** Laporan ini tidak menyatakan hasil training atau eksperimen.

## Perbaikan audit dan pembaruan r4

| Masalah | Akar masalah | Perbaikan | Bukti aman |
|---|---|---|---|
| ZIP data tidak terbaca konsisten | ZIP mengubah struktur ke `sessions/<id>`, manifest lama mempertahankan `path_rel` lokal, dan notebook memakai template kode | `package_data.py` menghasilkan `manifest.csv` root yang ditulis ulang; CLI dan notebook memakai manifest tunggal eksplisit | Fixture 11 sesi; 45 anggota tepat; 44/44 jalur cocok; manifest lokal tidak berubah |
| Refit bidang gagal saat piksel depth invalid | Vektor inlier titik valid di-reshape ke bentuk gambar yang mencakup titik invalid | Inlier dipetakan kembali melalui indeks `valid` untuk tiap refit, lalu dukungan sisi dihitung pada grid asli | Jalur kontrol produksi dengan RANSAC/SOR/least-squares diganti stub; kasus grid parsial, pusat, tepi, NaN, valid penuh, semua invalid, dan kandidat kurang |
| Resume lintas sesi terikat ke lokasi dan inventaris tidak lengkap | Fingerprint mencakup path runtime; cache reuse memakai variabel `sid` yang salah; import fold dapat melewatkan fold lama | Kontrak fingerprint logis berversi, cache memakai ID baris sesi, resume menginventarisasi semua fold sumber dan memvalidasi identitas/prediksi | Fixture pemindahan A→B→C, sumber read-only, reuse cache, fold lama untuk grup lain, serta penolakan mismatch |
| Sudut normal `θ` berbeda dari Bab II | Versi sebelumnya memakai eigenvector PCA terkecil | Normal `θ` kini berasal dari regresi lokal `z=aX+bY+c`; eigenvalue tetap menghitung `κ`. Versi fitur dinaikkan agar cache lama ditolak. | Fixture sintetis membedakan hasil regresi dan PCA serta menguji pembalikan orientasi normal |
| Ambang minimum titik lokal peka pada galat floating point | Box filter menghasilkan dukungan dekat bilangan bulat; nilai tepat 200 dapat tampak sedikit di bawah ambang | Dukungan dibulatkan ke bilangan bulat terdekat sebelum perbandingan | Fixture 199/200/201 titik pada jendela 21/31/41 px |

## Hasil verifikasi aman

- Tes lama terpilih: **24 lulus, 0 gagal, 0 dilewati**.
- Tes regresi baru: **10 lulus, 0 gagal, 0 dilewati**.
- Total source lokal: **34 lulus, 0 gagal, 0 dilewati**.
- Fixture packager: **11/11 sesi**, **44/44 file sesi**, **45 anggota ZIP**, 18 kandidat dan 9 ambang baseline. File tambahan tidak masuk; manifest lokal identik setelah proses.
- Grid bidang parsial: semua kasus yang diminta lulus; mask inlier mempertahankan koordinat invalid dan dukungan per sisi cocok dengan nilai fixture. Semua-invalid/kandidat kurang menghasilkan status gagal yang spesifik.
- Resume: perpindahan direktori tidak mengubah fingerprint logis; grup selesai dari sumber ikut inventaris; grup yang diminta tetap tersisa hanya bila belum selesai. Snapshot folder sumber tidak berubah.
- Notebook diperiksa sebagai JSON/AST; sel aktif hanya impor, konfigurasi, validate, plan dan preflight. Tidak ada sel training, inferensi, ekstraksi fitur, atau eksekusi notebook.
- ZIP kode r4 sebelumnya diekstrak dan 33 tesnya lulus. ZIP itu belum berisi pembulatan support terbaru; jangan unggah sebagai versi source lokal terkini.

## Gerbang metodologi dan interpretasi

Validitas konfigurasi, ketersediaan data, kesiapan metode, dan izin komputasi dilaporkan terpisah. Persetujuan prauji masih `false` dan `allow_training=false`; `protocol_ready` tetap `false`. Profil `pilot_diagnostic_session` memakai sesi sebagai proksi; `pilot_existing` memerlukan identitas fisik terverifikasi; `e2_pretest` hanya untuk preflight; `main_pending` tetap terkunci. Keputusan penelitian tidak diubah.

Fingerprint checkpoint lama tanpa kontrak identitas versi baru ditolak dengan alasan jelas. Cache fitur versi sebelum r4 juga ditolak karena definisi `θ` berubah. Fingerprint path-independent tidak menghapus pemeriksaan konten ilmiah, versi label, seed, grup, konfigurasi, kode, sumber, maupun integritas artefak. Saat cache dipakai tanpa dataset, hanya integritas artefak tersimpan yang terverifikasi. Hash isi sumber akan dicocokkan saat input kembali tersedia pada eksekusi berizin.

ZIP r4.2 membekukan aturan agregasi 11A/11B dan mengaktifkan persetujuan metode. Source lokal menahan perubahan itu karena naskah Bab III dan konteks kanonik masih menyatakan agregasi serta pemecah seri belum diputuskan. Yang diambil dari r4.2 hanya koreksi numerik dukungan titik.

## Batas yang belum diuji

- Kaggle runtime, GPU, dependensi lingkungan, pemasangan input cloud, dan persistensi output belum diuji.
- Tidak ada training, solver/IRLS, inferensi, ekstraksi fitur dari data nyata, regenerasi cache nyata, benchmark, RANSAC pada data, notebook run, atau unggahan.
- Tidak dibuat atau diperiksa payload dataset nyata. Preflight 11 sesi pada uji regresi menggunakan NPY sintetis ber-header saja.
- Tidak dibuktikan registrasi fisik RGB-depth, identitas semua lubang, ataupun mutu anotasi lewat tes kode ini.
- Paket data asli tidak dibuat atau dimasukkan ke ZIP kode.

| Aktivitas | Jumlah |
|---|---:|
| Training / solver fit | 0 |
| Inferensi | 0 |
| Ekstraksi fitur data nyata | 0 |
| Benchmark / eksperimen | 0 |
| Eksekusi notebook | 0 |
| Unggahan dataset / Kaggle | 0 |

File `REGRESSION-REPORT.md` mencatat rincian tes, akar masalah, fungsi yang berubah dan batas pemeriksaan.
