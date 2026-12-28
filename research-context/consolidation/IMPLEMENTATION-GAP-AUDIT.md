# Audit Celah Implementasi dan Konsistensi

Audit ini membandingkan proposal modular, catatan metodologi 25 Des, kode produksi, dan run eksperimen terbaru. Tidak ada kode atau naskah yang diubah.

## Ringkasan

Eksperimen A+ berhasil dijalankan di folder eksperimen dengan OOF dan kontrol yang dapat diverifikasi. Pipeline produksi `segment.py` belum menjadi implementasi A+ yang direncanakan. Kode dan persamaan regularisasi juga tidak identik. Hasil pilot membuktikan run eksperimen yang tercatat, bukan kesiapan pipeline utama.

## Regularisasi regresi logistik

### Formulasi

Persamaan proposal Bab II memakai rata-rata loss:

`J_mean(w,b) = (1/n) Σ_i ℓ_i(w,b) + (α/2)||w||²`.

`segment.py::fit_logistic` menghitung gradien data sebagai `Dᵀ(p−y)` tanpa pembagian `n`, lalu menambah `λw` pada gradien bobot. Intersep tidak diregularisasi. Objective efektif:

`J_sum(w,b) = Σ_i ℓ_i(w,b) + (λ/2)||w||²`, dengan λ=0,01.

### Hubungan dan dampak ukuran sampel

Membagi objective sum dengan `n` menghasilkan:

`J_sum/n = J_mean + (λ/(2n))||w||²`.

Karena itu λ=0,01 pada kode setara dengan koefisien mean-loss `α_eff=0,01/n`, bukan α=0,01. Untuk mempertahankan α=0,01 pada objective mean-loss, penalty sum memerlukan λ=n·0,01. Bila jumlah titik berubah dari 10.000 menjadi 30.000, kekuatan relatif penalty kode sekarang turun tiga kali terhadap loss rata-rata.

### Perubahan implementasi yang diperlukan jika mean-loss disetujui

Untuk parameter vektor `[b,w]`, gradien data menjadi `Dᵀ(p−y)/n`; gradien bobot mendapat tambahan `αw`. Hessian data menjadi `(D·W)ᵀD/n`; blok bobot mendapat tambahan `αI`. Kolom intersep tetap tanpa penalti: komponen regulerisasi pertama nol dan elemen Hessian intersep tidak menerima α. Implementasi sekarang memakai gradien/Hessian data berbentuk jumlah dan penalti `λI` pada blok bobot. Rencana perubahan tidak boleh diterapkan sampai persetujuan formula dan parameter.

### Dampak dan rekomendasi

- Angka 0,01 pada dua formulasi tidak memiliki arti yang sama. Jumlah titik aktual per fit harus dicatat setelah filter dan missing-value handling.
- Pilih satu formulasi sebelum eksperimen utama. Mean-loss dengan α tetap mudah dibandingkan ketika ukuran sampel antar-fold berbeda. Alternatifnya, pertahankan sum-loss dan skala λ sebanding dengan n.
- Bab III terbaru menetapkan α=0,01 tetap, bukan dipilih pada inner fold. Reviewer menyarankan α=0,01 sebagai nilai awal yang dapat dipertahankan untuk mean-loss, tetapi keputusan ini perlu persetujuan karena mengubah arti parameter. Jika α akan dipilih, daftar kandidat harus ditetapkan sebelumnya dan hanya dipilih melalui inner validation pada train luar; outer test tidak boleh dipakai. Mengubah status dari tetap menjadi tuning juga merupakan perubahan rancangan.
- Jangan mengubah kode atau persamaan tanpa persetujuan. Jika penalty berubah, koefisien/probabilitas berubah dan hasil A1/A3/A+ lama tidak identik dengan konfigurasi baru. Simpan run lama sebagai pilot dan buat versi baru.
- Definisikan `α/λ`, `w`, intersep `b`, `n`, dan standardisasi pada persamaan.

## Kesiapan implementasi M1–M4

| Aspek | Kode produksi | Run A+ | Celah |
|---|---|---|---|
| Nama/fitur | `segment.py::VARIANTS` A–D: h; h+θ; h+θ+κ; h+θ+κ+R. | M1=h; M2=h+θ+κ+R; M3=h+σz; M4=h+θ+κ+R+σz. | A–D tidak sama dengan M1–M4; kontrak fitur perlu diimplementasikan. |
| σz | Tidak ada pada jalur produksi. | A3 membentuk σz dari stack. | Butuh input stack, unit mm, dukungan minimum dan mask. |
| Missing | Fitur nonfinite membuat titik invalid. | A3 imputasi σz dengan median sampel latih fold. | Imputasi harus berada di dalam setiap fold agar bebas leakage. |
| Nested split | `lofo_eval` satu tingkat per grup folder/sesi. | A3 outer LOSO; RFsa LOSO/GROUP8 sensitivitas. | Nested leave-one-physical-hole-out belum tersedia. |
| Jendela | Default `win=31`, `min_pts=200`. | Run pilot menggunakan 31/200. | Kandidat dan validasi dalam rancangan utama belum terhubung. |
| Sampling | `lofo_eval(max_n=30000)` per grup; helper `fit_variant(max_n=60000)`. | A1/A3/RF A+ memakai 10.000 per sesi, stratified deterministic. | Unit dan batas sampling berbeda; banyak sesi per lubang dapat membobot lubang lebih besar. |
| Standardisasi | Mean/SD train fold; skala kecil jadi 1. | Run eksperimen memakai statistik training fold. | Prinsip selaras; perlu satu implementasi untuk semua model. |
| Regularisasi | Sum-loss + λ=0,01; intersep tanpa penalty. | A1/A3 memakai helper serupa. | Berbeda dengan mean-loss + α=0,01 pada proposal. |
| Threshold | LR memakai p≥0,5. | A+ memakai p≥0,5 tanpa postprocessing. | Bedakan hasil primer dari threshold terpilih pada diagnostik A1.3/A3. |
| Metrik | IoU, precision, recall, F1; AP belum ada di CLI. | Eksperimen menyimpan probabilitas dan AP/ROC-AUC. | Implementasi utama perlu metrik, aturan undefined, serta evaluasi per lubang. |
| Baseline | h>5 mm, komponen 8-arah terbesar, fill holes. | A3 punya G0/G1/G2; A+ memakai threshold primer p≥0,5. | Ambang/geometri perlu dikunci sesuai RQ. |

## Crosswalk nama model yang harus dijaga

| A+ konseptual | A3 LR | RF A+ / rfsa | A2 | Catatan |
|---|---|---|---|---|
| M1: h | H0 | M1 RF(h) | A2 M2 adalah LR(h); A2 M1 justru baseline | Nama A2 berbeda. |
| M2: h+θ+κ+R | D0 | M2 RF(h+geometri) | A2 M3 adalah LR(h+geometri) | Jangan samakan nomor. |
| M3: h+σz | H1 | M3 RF(h+σz) | Tidak ada pasangan A2 | A2 tidak menguji A+ M3. |
| M4: h+θ+κ+R+σz | D1 | M4 RF lengkap | Tidak ada pasangan A2 | A2 M3 tidak memuat σz. |

A1 memakai E2=LR(h), E3=LR(h+θ+κ+R), E4=RF(h), E5=RF(h+θ+κ+R). A1.3 memakai A/B/C/D bertingkat fitur LR. Baseline geometri tetap terpisah dari empat model A+.

## Sampling yang dapat direplikasi

Usulan untuk persetujuan: tetapkan cap per lubang fisik atau satu sesi primer per lubang sebelum membaca skor. Jangan biarkan lubang dengan banyak sesi memperoleh bobot latih lebih besar tanpa alasan. Gunakan sampling deterministik berstrata yang sama untuk M1–M4 pada setiap fold. Catat total n, jumlah per kelas, seed dan kondisi kelas tidak memenuhi minimum. Nilai 10.000 dari pilot adalah kandidat operasional; nilai 30.000/60.000 helper produksi bukan konfigurasi A+ yang tervalidasi.

## Akuisisi, validitas dan bidang

| Persoalan | Bukti terkini | Celah |
|---|---|---|
| Jarak | E2 mendukung ≤0,7 m sebagai kandidat; pilot A1–A3 direkam sekitar 0,7 m. | Konfirmasi jarak aktual dan prosedur pencatatan. |
| FPS/N | Konfigurasi 15 fps; pilot 27–30 frame; N belum final. | E2 pemilihan N belum dijalankan; praregistrasi lama berasal dari logika volume. |
| Kemiringan | Proposal menyebut vertikal <5° dengan waterpass; kode hanya warning tilt bidang >8°. | Tilt bidang mencampur orientasi kamera dan geometri jalan. Catat waterpass terpisah. |
| Drift | `capture.py`: median ROI pusat bingkai akhir−awal; tolak jika `abs(drift)>max(3σ,5mm)`. | Endpoint tidak menangkap semua gerak tengah; tetapkan definisi σ/ROI dan pengulangan. |
| Vdepth/Veval | Config pilot: margin kiri 250/kanan 200 px dan pita z −0,20/+0,15 m. A1/A3 mempertahankan domain tetap dalam run. | Config masih berstatus pilot; cakupan GT di luar V pada sebagian sesi. |
| Kesetaraan domain | A2 memverifikasi eval mask identik A1/A1.2; A3/RFsa memakai V A1. | Domain final belum ditetapkan; parameter kandidat dapat mengubah titik yang dievaluasi. |
| Bidang | A1/A2/A3 memakai B2 periferal dan dua refit dalam run. | Jalur default `features.py`/`segment.py` tidak seluruhnya identik dengan konfigurasi eksperimen. Kunci B2, orientasi, support, ring, SOR/voxel dan refit. |
| SOR/voxel | Cabang bidang A1 menggunakan SOR k=20/std=2 dan voxel 5 mm. | Bedakan cloud bidang dari grid fitur; eksperimen A2 mengubah beberapa faktor bersamaan. |

## L04, anotasi dan GROUP-8

L04 tidak boleh dikeluarkan berdasarkan performa. Audit rfsa menyertakan L04 dan memverifikasi input, split, mask, confusion, probabilitas, serta hitung σz. `influence.csv` melepas skor satu unit tanpa refit; itu bukan eksperimen melatih ulang tanpa L04.

Mahasiswa mengonfirmasi L10 dan L12 sebagai lubang fisik berbeda. GROUP-8 adalah skenario sensitivitas konservatif yang menahannya bersama, bukan bukti keduanya sama.

Label AI ITK-9 belum adjudikasi manusia. Audit mengukur sensitivitas terhadap anotasi, bukan menentukan label yang benar. Pertahankan OLD sebagai versi eksperimen sampai keputusan anotasi dibuat.

## Sumber

- Kode: `segment.py`, `features.py`, `capture.py`, `pothole.py`.
- Proposal modular: `thesis/manuscript/BAB_2.md`, `BAB_3.md` dan tautan subbabnya.
- Eksperimen: `experiments/a1_random_forest/`, `a12_cross_dataset/`, `a13_feature_diagnostics/`, `a2_adaptive_surface/`, `a3_uncertainty/`, `itk9_annotation_audit/`, `rf_a_plus/`, `rf_sigma_audit/`.
- Catatan 25 Des: `research-context/METODOLOGI-AKTUAL.md` dan `HASIL-EKSPERIMEN.md`; status A1–A3 di sana sudah usang.
