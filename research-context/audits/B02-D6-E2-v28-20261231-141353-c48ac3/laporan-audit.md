# Audit B02, D6, dan E2 — metodologi v28

**Tanggal:** 31 Desember 2026, WITA<br>
**Run:** `B02-D6-E2-v28-20261231-141353-c48ac3`<br>
**Status:** audit selesai; tidak ada parameter metodologi yang dibekukan.

## Ringkasan

Audit membaca 11 stack pilot ITK dan 22 stack E2. Semua 33 sumber dapat dibaca. B02 menghasilkan 57 potongan dan 103 perbandingan berpasangan. D6 menghasilkan 1.083 baris kehilangan, 18.981 ringkasan σz, dan nol kegagalan kandidat bidang. E2 menghasilkan statistik 22 rekaman dan 19 diagnostik bidang. Invariansi GT lulus pada seluruh 1.083 baris.

Hasil belum memvalidasi ambang D=5 mm, jarak fisik 70 cm, kemiringan tripod di bawah 5°, maupun registrasi RGB–depth. Semua keputusan itu masih memerlukan pemeriksaan terkontrol. Rekaman pilot dan E2 hanya menjadi bukti diagnostik.

## Jejak audit dan batas penggunaan

- Commit Git saat audit: `748818e`. Working tree sudah memiliki perubahan lokal; status relevan tercatat di [run-manifest.json](run-manifest.json).
- Input: manifest pilot untuk L01, L02, L03, L04, L06, L08, L09, L10, L12, L13, L14; 22 folder `data/datar_*`; konfigurasi r4.3 `itk_r43_full01`; CSV cakupan, imputasi, dan diagnostik bidang historis.
- Pemeriksaan akhir mencocokkan 257 hash berkas input. Semuanya identik. Tidak berubah data, label, metadata, cache bersama, hasil lama, naskah, atau data utama/uji.
- Sembilan stack pilot berisi 27 bingkai; L01/L02 masing-masing berisi 30. Totalnya 303. Semua stack E2 berisi 30 bingkai pada 15 fps. RGB tersedia dan K dinyatakan valid pada 22 rekaman E2.
- Status historis E2 dipertahankan: 16 `NOT_RECORDED`, 3 `pilot-e2`, dan 3 `invalid`. Tiga rekaman `invalid` tetap berstatus invalid. Statistik temporalnya disajikan sebagai diagnostik karena berkas terbaca, bukan sebagai rekaman yang diterima.
- Metadata registrasi RGB–depth tidak terdokumentasi eksplisit pada seluruh 22 E2. Kesamaan ukuran kisi tidak dianggap bukti registrasi.
- Mahasiswa mengonfirmasi L10 dan L12 sebagai dua lubang fisik berbeda. GROUP-8 hanya skenario sensitivitas konservatif, bukan bukti keduanya satu lubang. Identitas pilot lain tidak disimpulkan dari nama sesi.

### Lingkungan dan konfigurasi

Python 3.10.6, NumPy 2.2.6, SciPy 1.15.3, Matplotlib 3.10.7, Pillow 12.2.0. Bingkai mentah memakai milimeter; peta median tersimpan memakai meter; simpangan baku tersimpan memakai milimeter.

Vdepth memakai margin kiri 250 px dan kanan 200 px. Acuan `zmed` memakai kotak inklusif `[250,1079,120,600]`. Rentang depth memakai `0,05 < z < 3,00 m` serta pita relatif `[zmed−0,20, zmed+0,15] m`. B02 memakai prefiks 5, 10, 15, dan 20; T=27 untuk semua sesi; T=30 hanya untuk L01/L02. σz memakai `ddof=0` dan dukungan minimum `max(3, ceil(T/2))`.

D6 memakai K aktual, koordinat 3D dalam meter, B2 periferal inklusif `[400,880,210,510]`, SOR `k=20` dan pengali 2,0, voxel 2/5 mm, RANSAC 2.000 iterasi dengan seed 0 dan ambang 3/5/7 mm, normal menuju kamera, serta dua refit global dengan residu maksimum 5 mm. Dukungan lokal diuji pada jendela 21/31/41 px dengan minimum 200 titik. Veval adalah irisan Vdepth dan dukungan geometri.

E2 menghitung `D=P95(mₜ)−P5(mₜ)`. `mₜ` adalah median depth valid per bingkai pada ROI inklusif `[320,959,180,539]`. Selisih akhir−awal disimpan terpisah. Diagnostik bidang memakai voxel 5 mm dan ambang RANSAC 5 mm. Batas C14 tetap pending.

### Perintah reproduksi dan verifikasi

Audit penuh:

```powershell
python -B research-context/audits/B02-D6-E2-v28-20261231-141353-c48ac3/audit_b02_d6_e2.py
```

Kelanjutan dari checkpoint B02/D6:

```powershell
python -B research-context/audits/B02-D6-E2-v28-20261231-141353-c48ac3/audit_b02_d6_e2.py --resume-after-pilot
```

Finalisasi dari hasil tersimpan:

```powershell
python -B research-context/audits/B02-D6-E2-v28-20261231-141353-c48ac3/audit_b02_d6_e2.py --resume-finalization
```

Pass B02/D6 lengkap berlangsung 14:49:03–15:11:16 WITA, selama 22 menit 13 detik. E2 selesai pada proses lanjutan. Durasi E2 terpisah tidak tersimpan karena pemeriksaan grafik menemukan nama kolom yang keliru setelah CSV lengkap ditulis. Finalisasi terakhir berlangsung 84 detik. Rentang waktu dinding seluruh pekerjaan mencakup beberapa kelanjutan dan perbaikan; durasi parsial dicatat di manifest.

Pemanggil audit menggunakan `kaggle-aplus-pilot/aplus_v2/`, bukan salinan `aplus_v2/` di akar. Uji sintetis membuktikan paritas tepat dukungan geometri dengan `compute_local_features` untuk jendela 21/31/41 serta paritas batching RANSAC ambang 3/5/7 mm dengan `fit_plane_aplus`. Dua tes aman D6 yang ditargetkan lulus. Tidak ada training, pembelajaran mesin, prediksi segmentasi, pemuatan model untuk inferensi, eksekusi notebook, akses data uji akhir, upload, atau perubahan data asli.

## B02 — jumlah bingkai

Bobot antarsesi setara. Median depth dan σz adalah median antarpiksel per sesi, lalu diringkas antarsesi. Kolom terakhir adalah median P95 perubahan absolut berpasangan terhadap T=27. T=27 terhadap dirinya sendiri hanya pembanding identitas.

| T | Sesi | Median depth (mm) | Median piksel depth valid | Median piksel σz didukung | Median P95 |Δdepth| vs T=27 (mm) |
|---:|---:|---:|---:|---:|---:|
| 5 | 11 | 694,0 | 764.827 | 751.500 | 4,0 |
| 10 | 11 | 694,5 | 771.110 | 752.284 | 3,0 |
| 15 | 11 | 694,0 | 776.744 | 751.095 | 2,0 |
| 20 | 11 | 694,0 | 779.537 | 751.258 | 2,0 |
| 27 | 11 | 694,0 | 785.541 | 750.658 | 0,0; identitas |
| 30 | 2 | 688,0 | 785.226 | 750.107 | 1,0 |

Pada T=20→27, n=11, median P95 `|Δdepth|` 2,0 mm dan maksimum 4,5 mm. Median P95 `|Δσz|` 0,849 mm; maksimum 10,500 mm pada L04. Pada T=27→30, n=2, P95 `|Δdepth|` 1,0 mm pada keduanya. P95 `|Δσz|` adalah 3,745 mm pada L01 dan 0,276 mm pada L02.

T=20 dan T=27 layak dibawa sebagai kandidat uji pendahuluan. T=30 hanya didukung dua sesi. T=27 memiliki median 6.004 piksel depth valid lebih banyak daripada T=20, tetapi kestabilan fisiknya belum diketahui. L04 perlu ditinjau: median σz T=27 mencapai 7,972 mm dan perubahan σz 20→27 paling besar. Audit ini tidak memilih jumlah bingkai.

Rincian tersedia di [b02_per_sesi_T.csv](b02_per_sesi_T.csv), [b02_pasangan.csv](b02_pasangan.csv), [b02_ringkasan_per_T.csv](b02_ringkasan_per_T.csv), [grafik kestabilan depth](figures/b02-stabilitas-depth.png), dan [cakupan σz](figures/b02-dukungan-sigma.png).

## D6 — domain evaluasi, kehilangan GT, dan σz

Semua 57 prefiks berhasil membentuk enam kandidat bidang. Audit menilai 18 konfigurasi dukungan geometri per prefiks dan satu irisan kandidat umum. Semua 1.083 baris berstatus kandidat `ok`; tidak ada kegagalan bidang. Pada T=27 setiap sesi memiliki Vdepth 597.600 piksel. Veval irisan umum berisi 597.480 piksel.

Selisih 120 piksel berasal dari dukungan jendela 21×21 dengan minimum 200 titik. Koordinat diperiksa pada L01: 60 piksel di batas atas dan 60 di batas bawah. Jendela 31/41 px mempertahankan semua piksel Vdepth pada sesi itu. GT positif tidak hilang karena dukungan geometri pada 11 sesi.

Pada T=27, total 3.000.046 titik GT positif menjadi 2.577.279 pada Veval. Sebanyak 422.767 titik hilang, seluruhnya karena crop aktif. Kehilangan karena depth tidak valid, luar pita Vdepth, dan dukungan geometri masing-masing nol. Invariansi `GT awal = GT tersisa + empat kehilangan eksklusif` lulus pada semua 1.083 baris.

| Sesi | GT awal | GT di Veval | Hilang di luar crop | Cakupan GT | Kandidat imputasi σz |
|---|---:|---:|---:|---:|---:|
| L01 | 205.833 | 205.833 | 0 | 100,0% | 0 |
| L02 | 164.943 | 164.943 | 0 | 100,0% | 32 |
| L03 | 186.139 | 186.139 | 0 | 100,0% | 12 |
| L04 | 202.384 | 202.384 | 0 | 100,0% | 4 |
| L06 | 101.187 | 101.187 | 0 | 100,0% | 319 |
| L08 | 372.690 | 257.375 | 115.315 | 69,1% | 0 |
| L09 | 617.983 | 485.746 | 132.237 | 78,6% | 0 |
| L10 | 154.732 | 154.732 | 0 | 100,0% | 0 |
| L12 | 183.630 | 183.627 | 3 | 99,998% | 0 |
| L13 | 435.658 | 355.560 | 80.098 | 81,6% | 4 |
| L14 | 374.867 | 279.753 | 95.114 | 74,6% | 0 |

Untuk σz T=27, median dari median per sesi adalah 1,940 mm pada GT positif, 1,938 mm pada titik nonpositif, 2,166 mm pada pita dalam 2 px, dan 1,931 mm pada nontepi positif 2 px. Pita 4 px disimpan terpisah. σz diukur sebelum imputasi; nilai hilang tidak mengeluarkan titik dari Veval.

Rekonsiliasi full-T menemukan Vdepth 597.600 pada semua sesi, sama dengan r4.3. CSV historis mencatat Veval 597.600; Veval umum saat ini 597.480, selisih −120 per sesi akibat dukungan geometri 21×21. GT positif tersisa cocok dengan angka historis. L08/L09/L13/L14 cocok persis dengan kehilangan crop lama, termasuk 132.237 titik L09. L06 cocok pada 319 kandidat imputasi. L02 berbeda: T=27 menghasilkan 32 imputasi, sedangkan r4.3 mencatat 16. Selisih +16 belum terjelaskan dan perlu ditinjau pada rumus serta artefak r4.3 sebelum data utama.

Median depth tersimpan dan hasil hitung ulang full-T cocok dalam toleransi numerik kecil: median selisih absolut per sesi sekitar `1,5–1,7×10⁻⁵ mm`. Median selisih σz sekitar `0–2,4×10⁻⁷ mm`. Rekonsiliasi bidang memetakan 198 label kandidat lama tanpa ID tak terbaca. Nilai kandidat lama dan baru tidak dianggap identik karena jalur domain dan jumlah titik kandidat berbeda.

Data: [d6_kehilangan.csv](d6_kehilangan.csv), [d6_sigma.csv](d6_sigma.csv), [rekonsiliasi_r43.csv](rekonsiliasi_r43.csv), [rekonsiliasi_bidang_r43.csv](rekonsiliasi_bidang_r43.csv), [d6_plane_candidates.csv](d6_plane_candidates.csv). Visual: [kehilangan GT](figures/d6-kehilangan-T27.png), [median σz sesi](figures/d6-sigma-session-medians.png), serta [peta L08](figures/d6-peta-L08-T27.png), [L09](figures/d6-peta-L09-T27.png), [L13](figures/d6-peta-L13-T27.png), [L14](figures/d6-peta-L14-T27.png).

## E2 — kestabilan, jarak, dan bidang diagnostik

Semua 22 stack memiliki 30 bingkai pada 15 fps. Delapan target termasuk adegan lubang/galian, tujuh aspal kasar, dua kain berpola hitam, dan lima tipe lain. Sebanyak 19 target memenuhi ruang lingkup diagnostik bidang; tiga target polos/berkain tidak diperlakukan sebagai bidang acuan. RGB tersedia, tetapi korespondensi piksel RGB–depth tidak diuji.

| Jarak nominal | n | Median D (mm) | Q1–Q3 D (mm) | D>5 mm | Median σz per rekaman (mm) | Median sensor depth (mm) |
|---:|---:|---:|---:|---:|---:|---:|
| 0,50 m | 3 | 3,00 | 2,50–78,90 | 1/3 | 2,141 | 534,0 |
| 0,70 m | 14 | 8,775 | 1,75–25,8875 | 8/14 | 4,951 | 724,5 |
| 0,90 m | 5 | 3,00 | 2,00–9,00 | 2/5 | 3,403 | 861,5 |

Sebanyak 11/22 rekaman memiliki D>5 mm. ID lengkap ada di [e2_per_rekaman.csv](e2_per_rekaman.csv). D terbesar 230,95 mm muncul pada `datar_0p70m_023304`, target bertekstur rendah yang tidak diketahui. `datar_0p50m_171020` berstatus historis `invalid` dan D=154,8 mm. D besar juga muncul pada permukaan dan lubang. D tidak memisahkan gerak tripod dari perubahan objek, pemindaian, atau kegagalan stereo. Batas 5 mm belum layak menjadi aturan penolakan.

Pada kelompok nominal 0,70 m, median sensor depth per rekaman berkisar 656–1.135 mm. Angka sensor bukan pengukuran independen jarak fisik kamera-target. Sampel mencampur kain, aspal, lubang, dan permukaan tidak diketahui. Bukti lama hanya mendukung 70 cm sebagai titik awal uji, bukan rentang kerja 0,68–0,72 m.

Kesembilan belas diagnostik bidang berhasil. RMS residu berkisar 1,930–2,805 mm. Sudut normal terhadap sumbu optik berkisar 1,783–17,821°. Sudut ini bukan kemiringan tripod. Status C14 semuanya `unassessed` karena batas numerik masih pending; tilt fisik tidak diukur.

Data: [e2_per_rekaman.csv](e2_per_rekaman.csv), [e2_per_frame.csv](e2_per_frame.csv) untuk seluruh deret mₜ, [e2_plane_candidates.csv](e2_plane_candidates.csv), dan [e2_ringkasan_kelompok.csv](e2_ringkasan_kelompok.csv). Gambar target: [contact sheet RGB](figures/e2-rgb-contact-sheet.png), [D dan σz menurut jarak](figures/e2-jarak-dan-stabilitas.png). Sumbu σz memakai skala log; garis 5 mm hanya menandai calon.

## Pertanyaan keputusan

| Pertanyaan | Hasil terukur dan n | Interpretasi | Batas bukti | Usulan | Uji fisik yang diperlukan |
|---|---|---|---|---|---|
| T yang layak dan bukti 30 vs 27? | T=20→27: n=11, median P95 `|Δdepth|` 2,0 mm, maksimum 4,5 mm. T=27→30: n=2, P95 depth 1,0 mm pada keduanya; P95 σz 0,276–3,745 mm. | T=20 dan 27 menjadi kandidat uji pendahuluan. T=30 belum didukung sampel cukup. | T=27 bukan ground truth; toleransi stabilitas belum ditetapkan. | Bandingkan T=20/27 dalam pilot terkendali; jangan bekukan dari tabel ini. | Rekam target diam dan gangguan tripod terukur, dengan pengulangan. |
| Seberapa jauh bukti mendukung 70 cm? | Nominal 0,70 m: n=14, median D 8,775 mm, 8/14 di atas 5 mm, median sensor depth 724,5 mm. | 70 cm adalah titik awal uji, bukan rentang tervalidasi. | Jarak nominal dan median sensor bukan ukuran fisik; target campuran. | Uji 0,68/0,70/0,72 m terukur dengan target sesuai. | Ukur kamera ke bidang target dan dokumentasikan pengulangan serta tilt. |
| D=5 mm sebagai batas penolakan? | 11/22 rekaman E2 melewati 5 mm. | Bukti tidak mendukung penolakan otomatis pada 5 mm. | D tidak mengisolasi gerak kamera; sejumlah target tidak stabil atau tak dikenal. | Gunakan hanya sebagai indikator diagnostik sampai diuji. | Rekam tripod diam dan gangguan terukur; ukur false reject dan deteksi gangguan. |
| Dampak crop 250/200 dan bukti area aktif? | 422.767/3.000.046 GT positif hilang. L08 115.315; L09 132.237; L13 80.098; L14 95.114. | Crop mengurangi cakupan secara material pada empat sesi. | Anotasi RGB; registrasi RGB–depth belum terukur. | Tinjau L08/L09/L13/L14 dan L12; laporkan cakupan. | Verifikasi RGB–depth pusat/tepi dan anotasi pada margin. |
| Kehilangan GT, imputasi, sesi untuk ditinjau? | T=27: 422.767 luar crop; 0 depth invalid, 0 luar pita, 0 geometri. Imputasi kandidat 371: L02 32, L03 12, L04 4, L06 319, L13 4. | Kehilangan GT berasal dari crop; σz hilang tidak mengeluarkan titik dari Veval. | L02 berbeda 16 imputasi dari r4.3. | Tinjau L08/L09/L13/L14, L12 (3 titik), L06, L02, dan L04. | Audit anotasi/registrasi serta karakterisasi σz sebelum keputusan utama. |

## Tindakan tersisa sebelum pembekuan

1. Telusuri L02: bandingkan masker dukungan, penyebut, dan artefak `imputasi_sigma_n` r4.3. Jangan mengubah angka agar cocok.
2. Ukur registrasi RGB–depth di pusat dan tepi dengan target berpola; laporkan n, median, dan P95 galat piksel.
3. Ukur D saat tripod diam dan saat diberi gangguan terkontrol. Ukur jarak 0,68/0,70/0,72 m dan tilt fisik <5°.
4. Tinjau anotasi/area aktif L08, L09, L13, L14, dan L12. Dokumentasikan L06/L02 untuk dukungan σz.
5. Tetapkan T, crop, D, dan batas C14 sebelum data utama. Mahasiswa/dosen tetap memutuskan pembekuan.

## Berkas hasil

[inventaris.csv](inventaris.csv) · [b02_per_sesi_T.csv](b02_per_sesi_T.csv) · [b02_pasangan.csv](b02_pasangan.csv) · [b02_ringkasan_per_T.csv](b02_ringkasan_per_T.csv) · [d6_kehilangan.csv](d6_kehilangan.csv) · [d6_sigma.csv](d6_sigma.csv) · [rekonsiliasi_r43.csv](rekonsiliasi_r43.csv) · [rekonsiliasi_bidang_r43.csv](rekonsiliasi_bidang_r43.csv) · [e2_per_rekaman.csv](e2_per_rekaman.csv) · [e2_per_frame.csv](e2_per_frame.csv) · [e2_plane_candidates.csv](e2_plane_candidates.csv) · [e2_ringkasan_kelompok.csv](e2_ringkasan_kelompok.csv) · [audit_b02_d6_e2.py](audit_b02_d6_e2.py) · [run-manifest.json](run-manifest.json).
