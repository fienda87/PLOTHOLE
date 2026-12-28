# LITERATUR-RESEARCH-GAP

> Diperbarui: 2026-12-25. Sumber: Tabel 2.1/2.2 naskah v121 (telaah 16 studi), vault `konteks-skripsi-v6.md` §8, `2026-12-22-verifikasi-angka-tabel21.md`, `2026-12-19-kajian-literatur-3d-pothole-segmentasi.md`, `data/citation_pool.json`.
> Aturan: pernyataan penulis dipisahkan dari interpretasi agen. Keterbatasan/future work penulis ditandai UNKNOWN jika tidak tercatat dari sumber yang ditelaah. Jangan mengutip DOI yang tidak tercantum di sumber.

## 1. Status telaah

Ditelaah teks penuh: Eggen & Fan (2026), Fan dkk. (2020), Fan dkk. (2022), Nawale dkk. (2023), Wang dkk. (2023), Cheng dkk. (2026, Subbab 5.5), Sun dkk. (2025, hlm. 7 & 10), Cățbeanu & Miclescu (2024). Ditelaah dari judul+abstrak: X. Ma dkk. (2023), R. Ma dkk. (2023). Ditelaah dari judul saja: Dong dkk. (2024). Sisanya dari bagian yang tersedia.

## 2. Daftar literatur terverifikasi / tersedia

### 2.1 Eggen & Fan (2026) — ditelaah teks penuh, relevansi tertinggi
- Judul/venue: tile-based pothole classification pada point cloud MLS; ISPRS Annals. DOI `10.5194/isprs-annals-XI-2-2026-447-2026`.
- Penulis: Eggen & Fan. Tahun: 2026.
- Sensor: mobile laser scanning (MLS). Dataset: 121/122 lubang (tile 2 m).
- Metode: ensemble Random Forest + XGBoost dibandingkan PointNet++; validasi silang 5 lipatan.
- Fitur (per tile): kurvatur, kedalaman global, kedalaman lokal, slope. Ablasi informal + SHAP.
- Output: klasifikasi lubang/bukan per tile. GT: label tile. Metrik: balanced accuracy, PR-AUC.
- Hasil (penulis): ensemble balanced accuracy 89,8%, PR-AUC 86,3%; PointNet++ 86,2% / 86,9%.
- Keterbatasan penulis: UNKNOWN dari catatan (tidak dikutip di sumber tersimpan).
- Interpretasi agen: unit evaluasi tile, bukan per titik; ablasi one-feature-out dilakukan per tile; fitur saling menggantikan pada skala agregat. Relevansi: pendekatan fitur geometri buatan tangan pada data jalan 3D terdekat dengan skripsi; pembeda utama skripsi = per titik + stereo pasif + ablasi sistematis.
- Catatan gambar: Gambar 2.3 & 2.10 naskah memakai figurnya (CC BY 4.0, atribusi dicantumkan).

### 2.2 Fan dkk. (2020) — ditelaah teks penuh; sumber dataset eksternal E4
- Venue: IEEE TIP 29:897–908. DOI `10.1109/TIP.2019.2933750`.
- Sensor: kamera stereo pasif. Dataset: tiga dataset stereo publik (repo `ruirangerfan/stereo_pothole_datasets`, MIT; dataset1 22 frame, dataset2 40, dataset3 5).
- Metode: disparity transformation + ambang Otsu; permukaan jalan dimodelkan kuadratik + least squares + vektor normal + RANSAC; selisih peta aktual vs model mendeteksi lubang.
- Fitur: model permukaan (bukan fitur per titik untuk klasifikasi). Output: deteksi piksel + point cloud lubang.
- Metrik/hasil (penulis): deteksi berhasil 98,7%; akurasi piksel 99,6% pada tiga dataset.
- Keterbatasan penulis: UNKNOWN dari catatan.
- Interpretasi agen: evaluasi per piksel tanpa ablasi fitur; permukaan kuadratik (bukan planar). Relevansi: dasar E4 validasi tambahan (20 frame ≈ 6 lubang H1–H6); pilarnya bidang referensi stereo.

### 2.3 Fan dkk. (2022) — ditelaah teks penuh
- Venue: IEEE TCYB 52(7):5799–5808. DOI `10.1109/TCYB.2021.3060461`.
- Sensor: stereo pasif (RTX 2080 Ti untuk CUDA). Metode: transformasi perspektif + roll; SGM; superpixel SLIC; ambang adaptif; connected component labeling.
- Fitur: — (ambang disparitas). Output: deteksi lubang per piksel.
- Hasil (penulis): deteksi 98,7%; F-score keseluruhan tertinggi 89,42% (>3% dari karya sebelumnya). Terverifikasi ke PDF.
- Keterbatasan penulis: UNKNOWN dari catatan. Interpretasi: tanpa ablasi fitur per titik; GPU kelas tinggi.

### 2.4 Cheng dkk. (2026) — ditelaah teks penuh (Subbab 5.5)
- Venue: Remote Sensing 18(7):1008. DOI `10.3390/rs18071008`.
- Sensor: kamera konsumen (SfM). Metode: PointPaveSeg, segmentasi point cloud dengan long-tail learning.
- Hasil (penulis): mIoU 78,45%; akurasi 95,43%. Pengukuran manual kedalaman pada **17 lubang**; permukaan utuh sekitar bibir sebagai acuan lokal; lima titik terukur terdalam; nilai terbesar dipakai (Subbab 5.5).
- Keterbatasan penulis (kutipan catatan): kepadatan titik memengaruhi representasi fitur; salah positif dekat lubang.
- Interpretasi: ablasi terbatas arsitektur jaringan; label per titik ada, fitur dipelajari jaringan. Relevansi: sumber prosedur acuan lokal pengukuran kedalaman maksimum yang diadaptasi skripsi (5 posisi × 3 putaran = adaptasi sendiri).

### 2.5 Sun dkk. (2025) — ditelaah teks penuh (bagian relevan)
- Venue: IEEE Access. DOI `10.1109/ACCESS.2025.3531766`.
- Sensor: Azure Kinect DK (ToF aktif). Dataset: 3 modul cetakan beton C30 (bukan jalan nyata); GT alginat.
- Metode: statistical filter + voxel + RANSAC + Euclidean clustering + alpha shape → volume.
- Hasil (penulis): galat volume rata-rata 3,61%; 96,4% @90 cm tanpa cahaya.
- Keterbatasan penulis (kutipan catatan, hlm. 7 & 10): pilihan parameter alpha shape memengaruhi mutu rekonstruksi; skenario pengambilan data memengaruhi hasil; kondisi ideal/air/cahaya diakui.
- Interpretasi: tidak melaporkan IoU/F1 per titik dan ablasi; objek uji cetakan. Relevansi: titik awal kerangka v5.2 (kini hanya konteks); contoh klaim yang harus di-hedge.

### 2.6 Nawale dkk. (2023) — ditelaah teks penuh
- Venue: ICMEReLDA. DOI `10.1109/icmeralda60125.2023.10458201`.
- Sensor: iPhone LiDAR + dataset publik (S3DIS). Metode: PotholeGuard — segmentasi semantik point cloud, modul Feature Augmenter + KNN; fitur dipelajari jaringan.
- Hasil (penulis): OA 91,5%, mIoU 75,3% — **pada S3DIS (dataset ruang dalam), bukan lubang jalan** (dicatat eksplisit di naskah).
- Keterbatasan penulis: UNKNOWN. Interpretasi: angka tidak bisa dibandingkan dengan lubang jalan; ablasi terbatas modul.

### 2.7 Wang dkk. (2023) — ditelaah teks penuh
- Venue: Construction and Building Materials. DOI `10.1016/j.conbuildmat.2023.132499`.
- Sensor: kamera HD multi-view (SfM, PP-SfM). Metode: Trans-3D-Seg (segmentasi 3D berbasis transformer).
- Hasil (penulis): akurasi 93,44%, F1 92,58% (terverifikasi ke PDF). Galat dimensi fisik tidak dilaporkan.
- Interpretasi: label per titik ada; ablasi pada komponen jaringan, fitur dipelajari.

### 2.8 Wang dkk. (2025)
- Venue: ISPRS Archives XLVIII-4-W14-2025, hlm. 291. DOI `10.5194/isprs-archives-XLVIII-4-W14-2025-291-2025`.
- Sensor: ZED 2i (stereo pasif) + LiDAR; Mask R-CNN pada citra; fusi lintas modal.
- Hasil (penulis): galat kedalaman 12,53% pada 40 km/jam (terverifikasi); cuaca ekstrem dan lubang kecil menurunkan akurasi.
- Interpretasi: segmentasi dan ablasi pada citra, bukan per titik 3D.

### 2.9 Cai dkk. (2025)
- DOI `10.1109/ACCESS.2025.3549835` (5 penulis).
- Sensor: kamera + LiDAR (KITTI Road). Metode: PP-DETR pelokalan ROI + deskriptor kekasaran; Mean-shift.
- Hasil (penulis): presisi 89,3% (disebut "akurasi" di kesimpulan), recall 91,5%; galat ukur ≤15%.
- Keterbatasan penulis (kutipan catatan): ambang sulit; sisa titik non-lubang di tepi berdensitas rendah. Interpretasi: membandingkan kekasaran sebagai fitur tunggal — berbeda dari ablasi inkremental/LOO.

### 2.10 Faisal & Gargoum (2025)
- Venue: Automation in Construction 172:106006. DOI tidak tercatat di sumber tersimpan (UNKNOWN di catatan; terverifikasi keberadaannya via Cheng 2026).
- Sensor: LiDAR mobile. Metode: analisis kelengkungan, delineasi batas, voxelization.
- Hasil (penulis): galat ukur 3–10% hingga 205 titik/m²; deteksi 73% pada 109 titik/m² (acuan = pengukuran manual). Terverifikasi ke PDF.
- Interpretasi: fitur lokal dipakai tanpa ablasi; evaluasi bukan per titik.

### 2.11 Zhong dkk. (2025)
- DOI UNKNOWN dari catatan.
- Sensor: kamera depth + point cloud; YOLOv8; batas berbasis kehalusan permukaan; filter elevasi. Vektor normal & kekasaran disebut tanpa ablasi.
- Hasil (penulis): presisi 95,8%, recall 93,3%, F1 94,53% (terverifikasi). Oklusi & point cloud tak lengkap menurunkan akurasi.
- Interpretasi: evaluasi kotak 2D.

### 2.12 Anusree & Rahiman (2021)
- Metode (catatan): estimasi volume lubang dari kamera stereo pasif, disparitas + ambang histogram pada depth map; evaluasi presisi/recall/F-score piksel pada tiga dataset citra. Hasil: volume terestimasi; galat volume terhadap acuan fisik tidak dilaporkan.

### 2.13 Cățbeanu & Miclescu (2024) — ditelaah teks penuh
- Venue: ISPRS Archives XLVIII-2-W8-2024, hlm. 77. DOI `10.5194/isprs-archives-xlviii-2-w8-2024-77-2024`.
- Sensor: kamera aksi (GoPro time-lapse), fotogrametri SfM jarak dekat. Dataset: 32 lubang.
- Hasil (penulis): RMSE volume 0,16–0,18 dm³, R² 0,98–0,99 terhadap TLS/LiDAR; butuh skala dan titik kendali.
- Interpretasi: kelompok estimasi volume tanpa label per titik.

### 2.14 X. Ma dkk. (2023) & R. Ma dkk. (2023) — judul+abstrak saja
- X. Ma: Measurement Science and Technology, DOI `10.1088/1361-6501/acdb8d`; MLS, jarak ke bidang lokal, clustering, skewness.
- R. Ma: SPIE CISAT, DOI `10.1117/12.3004073`; improved normal vector distance untuk fitur geometri; sensor tidak dirinci.
- Isi eksperimen tidak dapat dipastikan (ditandai "–" di Tabel 2.2).

### 2.15 Dong dkk. (2024) — judul saja
- Applied Energy? AEI 60:102378 (catatan: judul saja). DOI UNKNOWN. Angka evaluasi tidak dapat dikutip.

### 2.16 Ma dkk. (2022) — review
- Review (Transportation / Traffic Safety Engineering). Menyebut fitur lokal secara umum; dimuat di Tabel 2.2 sebagai tinjauan. DOI tidak tercatat (UNKNOWN). Dipakai di latar belakang untuk "bentuk dan kedalaman lubang menentukan bagian perkerasan yang perlu ditangani".

### 2.17 Literatur metode/teoritis (dipakai naskah)
- Guo dkk. (2021), IEEE TPAMI 43(12):4338–4364, DOI `10.1109/TPAMI.2020.3005434` — definisi segmentasi 3D per titik (v121 mengoreksi 2020→2021).
- Varma & Simon (2006) — nested cross-validation (ditambahkan v121 3.3.7).
- Arlot & Celisse (2010) — pemisahan lipatan mencegah kebocoran antartitik bertetangga.
- Szeliski (2022) — stereo, proyeksi pinhole, rambatan galat (hlm. 56–57, 756).
- Fischler & Bolles (1981) — RANSAC.
- Pauly dkk. (2002) — surface variation (dasar κ).
- Rusu & Cousins (2011) — PCL: SOR, voxel grid.
- Hosmer dkk. (2013) — regresi logistik.
- Kementerian PU (2011) Pedoman Bina Marga 001-1/M/BM/2011 — definisi lubang hlm. 4; ambang dangkal/dalam 50 mm hlm. 13.
- Badan Pusat Statistik (2025) — statistik jalan (dipakai di Bab 1: 8,96% rusak, 28,92% rusak berat, total 539.524 km, hlm. 31 Tabel 3.2; **angka ini berasal dari review dosen + GPT, belum dicek ke PDF resmi BPS** — perlunya verifikasi).
- Luxonis (2021, 2026) — spesifikasi OAK-D Lite.

## 3. Kandidat gap penelitian (status bukti)

Gap resmi naskah (ter-hedge): *"kombinasi ablasi inkremental + penghilangan satu fitur secara sistematis, keluaran biner per titik, dan sensor stereo pasif belum ditemukan pada artikel yang ditelaah."* Empat pembeda: Eggen & Fan 2026 (ablasi per tile, bukan per titik), Fan 2020/2022 (stereo piksel tanpa ablasi fitur), Cai 2025 (fitur tunggal, bukan ablasi), kelompok volume (tanpa label per titik).

Kandidat gap yang diminta konteksnya (G1–G6). Catatan: **label G1–G6 tidak ditemukan di catatan vault 18–24 Des**; yang ada hanya daftar G1–G5 lama (era volume, arsip 17 Des, dinyatakan belum terverifikasi). Status di bawah disusun dari bukti literatur yang tersedia + status pengujian di penelitian kita:

| Gap | Status bukti literatur | Status pengujian kita |
|---|---|---|
| G1. Adaptive road surface modeling | Fan 2020 memakai permukaan kuadratik+normal+RANSAC; Cheng 2026 acuan lokal di bibir; belum ada yang menggabungkan bidang planar adaptif per sesi + RANSAC periferal eksplisit pada stereo pasif (bukti lemah, perlu telaah tambahan) | Kandidat perbaikan preprocessing A2 (RANSAC periferal); pilot menemukan bidang RANSAC jatuh di dasar cekungan (L03/L09/L14) — bukti masalah nyata, solusi belum diuji |
| G2. Multi-feature geometric segmentation (ablasi fitur h/θ/κ/R per titik) | Eggen & Fan 2026 ablasi per tile; Cai 2025 fitur tunggal; tidak ditemukan ablasi sistematis per titik pada stereo pasif | Pertanyaan inti skripsi (RQ1/RQ2); belum diuji pada data utama; uji asap LOFO pada data eksternal Fan menunjukkan urutan A<B<C<D (indikatif, bukan hasil) |
| G3. Uncertainty-aware segmentation | Tidak ditemukan studi pothole yang memakai uncertainty per titik dalam telaah (bukti: ketiadaan, bukan klaim mutlak) | Kandidat kontribusi A3; hipotesis tambahan; keluar dari judul kandidat saat ini |
| G4. Boundary-aware volume reconstruction | Volume di luar cakupan skripsi (1.5.j); Cățbeanu 2024 & Sun 2025 mengestimasi volume tanpa boundary-refinement berbasis karakteristik kesalahan | Tidak diuji; di luar cakupan |
| G5. Geometry-based instance separation | Naskah membatasi satu lubang per sesi (1.5.d); tidak ditelusuri sebagai gap | Tidak diuji; di luar cakupan |
| G6. RGB dan geometric feature fusion | Tidak ditemukan fusi fitur RGB+geometri per titik untuk pothole stereo pasif dalam telaah (Zhong 2025 memakai YOLOv8 citra + elevasi, bukan fusi fitur per titik) | Alternatif arah C jika pendekatan geometris belum memadai; belum keputusan final |

Klaim yang telah DICABUT dan tidak boleh dipakai lagi:
- "ablasi fitur geometri belum pernah dilakukan" (Eggen & Fan sudah, per tile);
- "fitur lokal belum pernah dipakai" (MLS 2023, PotholeGuard sudah);
- "belum ada yang memakai OAK-D Lite" (bukan argumen ilmiah);
- "Sun tidak punya segmentasi" (tidak akurat);
- klaim "murah" tanpa sitasi;
- perbandingan langsung angka antarstudi (sensor, unit keluaran, sumber label berbeda — caveat 2.11 v121).

## 4. Pool sitasi cadangan (belum dipakai naskah)

`data/citation_pool.json` (14 paper pothole 2021–2025, mis. PotholeGuard-like, YOLOv8+point cloud fusion, Raspberry robot, binocular+cross-modal) — hanya judul+DOI, belum ditelaah; tidak dipakai di Bab I–III.

## 5. Tugas literatur terbuka

1. Daftar Pustaka final (via Mendeley user) harus menambah: **Guo dkk. (2021)** dan **Varma & Simon (2006)**; DOI beberapa studi (Ma 2022, Faisal 2025, Zhong 2025, Dong 2024, Pauly 2002, Hosmer 2013, dll.) belum tercatat — isi via Mendeley, jangan dikarang.
2. Verifikasi angka BPS (8,96% / 28,92% / 539.524 km, hlm. 31) ke PDF resmi.
3. Jika gap G1 (adaptive surface) diangkat, perlu telaah tambahan yang spesifik.
