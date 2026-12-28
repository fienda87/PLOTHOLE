# Sintesis Bukti Empiris untuk RQ1 dan RQ2

## Lingkup interpretasi

Sintesis memisahkan model A+ M1–M4, label OLD/AI, skema split, dan unit agregasi. Angka berikut adalah pilot deskriptif, bukan estimasi kinerja data utama atau bukti signifikansi. Dataset Fan hanya konteks eksploratif eksternal.

Definisi kontras: RQ1 `M2−M1` dan `M4−M3`; RQ2 `M3−M1` dan `M4−M2`. Selisih IoU dinyatakan dalam poin persentase (pp). Mean/median dan jumlah unit naik/seri/turun berasal dari selisih berpasangan yang tidak dibulatkan sebelum agregasi.

## Crosswalk nama model

Nama model A2 berbeda dari A+ yang menjadi rancangan skripsi. Jangan membaca kode M1–M3 A2 sebagai M1–M3 A+.

| Eksperimen | M1 | M2 | M3 | M4 | Jenis pembanding |
|---|---|---|---|---|---|
| A1 | E2: LR(h) | E3: LR(h,θ,κ,R) | — | — | E1 baseline; E4 RF(h); E5 RF penuh. |
| A1.3 | A: LR(h) | B: LR(h,θ); C: LR(h,θ,κ); D: LR(h,θ,κ,R) | — | — | E1/E4/E5 pembanding. |
| A2 | baseline h>5 mm | LR(h) | LR(h,θ,κ,R) | — | M1–M3 diuji pada permukaan P0–P3/C. |
| A3 | H0: LR(h) | D0: LR(h,θ,κ,R) | H1: LR(h,σz) | D1: LR(h,θ,κ,R,σz) | Nama A+ untuk sintesis disusun ulang menjadi M1–M4. |
| RF A+ / rfsa | RF(h) | RF(h,θ,κ,R) | RF(h,σz) | RF(h,θ,κ,R,σz) | Ini benar-benar pemetaan A+ M1–M4, classifier RF. |

Pada A2, M1 bukan logistic regression dan M3 tidak sama dengan A+ M3. A2 adalah ablation terhadap permukaan referensi dengan tiga metode segmentasi di atas.

## RQ1 — θ, κ, R setelah h

### Regresi logistik, ITK-11, label OLD, LOSO sesi

Crosswalk A3: M1=H0, M2=D0, M3=H1, M4=D1.

| Kontras | ΔIoU mean | Median | Naik/seri/turun | Makna terbatas |
|---|---:|---:|---:|---|
| M2−M1 | −0,70 pp | −0,47 pp | 2/1/8 | Geometri lokal tidak memberi peningkatan IoU yang konsisten setelah h. |
| M4−M3 | −0,53 pp | −0,40 pp | 3/1/7 | Pola serupa saat σz tersedia. |

F1 memberi arah serupa: M2−M1 mean −0,63 pp, 2/1/8; M4−M3 mean −0,45 pp, 3/1/7. A1.3 juga melaporkan tambahan θ/κ/R tidak memberi keunggulan IoU konsisten; h mendominasi. Ini tidak membuktikan fitur geometri lokal tidak berguna di data utama.

### Sensitivitas dataset/anotasi

- **Fan internal, 17 kelompok LOGO**: LR E3−E2 (h+θ+κ+R dibanding h) mean +0,55 pp, median +1,23, 10/0/7; E5−E4 RF mean +1,60 pp, median +0,35, 9/0/8. Ini bukan kontras A+ ITK dan tidak boleh digabung.
- **Transfer ITK→Fan**: model tambahan turun kuat dibanding baseline/h; menandakan pergeseran domain dapat mengubah efek fitur.
- **ITK-9 OLD vs AI**: pada LOSO-9, tambahan geometri A1.3 B−A mean −0,17 pp pada OO, tetapi −0,47 pp pada AA. D−A mean −0,22 pp OO dan −0,16 pp AA. Hasil AI sensitif pada anotasi dan perubahan indeks latih; anotasi AI belum ditetapkan sebagai label benar.
- Audit `itk9-02` menemukan IoU OLD–AI makro 0,8403 pada domain evaluasi; L12 0,5692 dan L10 0,7136. Selisih besar muncul terutama pada luas/batas. Ini mengurangi kepastian interpretasi perubahan kecil di bawah satu pp.

### Bidang referensi

A2 memberi bukti bahwa cara membentuk bidang dapat mengubah hasil segmentasi. Pada A2-M1 (baseline geometris), P1 periferal−P0 global memberi mean IoU +13,82 pp, tetapi median hanya +1,93 pp; P1 menang pada 7/11 sesi. Perubahan terkonsentrasi pada L03 (+52,60 pp), L14 (+66,89 pp), dan L01 (+23,52 pp), sedangkan beberapa sesi sedikit turun. Jadi mean besar tidak menggambarkan peningkatan seragam.

Kontrol C robust planar mencapai mean IoU 67,96% dan median 64,45% pada A2-M1; P1 mencapai 60,19% dan median 61,48%. C−P1 mean +7,77 pp, sedangkan median +3,35 pp; C menang pada 7/11 sesi. Nilai itu bukan alasan menetapkan C sebagai bidang final. P0/P1 dan P2/P3/C berbeda dalam kandidat titik, SOR/voxel, sampling voxel, robust loss, refit dan bentuk permukaan. Efek tidak terisolasi pada satu komponen.

Peningkatan P1−P0 pada L03/L14 menunjukkan pilihan bidang dapat mengubah h dan segmentasi, tetapi tidak memastikan komponen penyebab atau generalisasi. Karena itu estimasi bidang harus diputuskan dan diuji lebih dahulu pada protokol yang sama untuk semua model, dengan kriteria label-buta dan diagnostik dukungan/residu. A2 bukan kontribusi primer A+ karena fokusnya representasi bidang, desainnya mengubah beberapa faktor sekaligus, serta konfigurasi C/P3 belum menjadi kontrak metode skripsi.

Pilot awal melaporkan bidang jatuh ke cekungan pada L03/L09/L14. A1/A2 menahan L09 walau IoU sangat rendah. Bidang yang salah dapat membuat semua klasifikator/fitur menerima h yang keliru; perbedaan skor model harus dibaca bersama diagnostik bidang.

### Redundansi dan sensitivitas derau

A1.3 melaporkan fitur h jauh lebih diskriminatif daripada θ/κ/R pada ITK; A1 melaporkan E5−E4 −0,77 pp mean, dengan 6 sesi naik dan 5 turun. Keduanya mendukung kehati-hatian pada klaim kontribusi unik dan kemungkinan redundansi, bukan bukti redundansi kausal.

Sumber yang dibaca belum menyediakan evaluasi derau sintetis E3 pada data A+ nyata yang sebanding dengan M1–M4. E3 `cell×t_hole` di `research-context/HASIL-EKSPERIMEN.md` adalah eksperimen volume sintetis lama dan berstatus tidak berlaku. Status untuk ketahanan derau A+: belum terjawab.

## RQ2 — nilai tambahan σz

### Regresi logistik, ITK-11, label OLD, LOSO sesi

| Kontras | ΔIoU mean | Median | Naik/seri/turun | F1 Δ mean | Bukti |
|---|---:|---:|---:|---:|---|
| M3−M1 | +0,34 pp | 0,00 pp | 5/1/5 | +0,38 pp | A3 H1−H0. |
| M4−M2 | +0,51 pp | 0,00 pp | 5/1/5 | +0,56 pp | A3 D1−D0. |

Perubahan agregat FP/FN LR: M3−M1 menambah 23.813 FP dan mengurangi 21.643 FN; M4−M2 menambah 26.715 FP dan mengurangi 28.358 FN. Jadi perubahan recall/presisi mencerminkan pertukaran kesalahan, bukan peningkatan seragam. Interval bootstrap deskriptif A3 mencakup nol untuk dua kontras IoU.

### Sensitivitas pada sembilan sesi dan anotasi

Pada audit OLD LOSO-9, A3 H1−H0 mean +0,30 pp, median +0,06, 5/0/4; D1−D0 +0,84 pp, median +0,93, 5/0/4. Pada GROUP-8 berbobot sesi, +1,10 dan +1,21 pp; berbobot kelompok +1,03 dan +1,15 pp. Dalam kondisi AI, hasil berubah (LOSO-9 H1−H0 +1,15; D1−D0 +1,27 pp). Audit anotasi menunjukkan arah tambahan σz pada beberapa agregasi lebih positif di AI daripada OLD. Ini bukti sensitivitas label, bukan alasan memilih anotasi AI.

RF tidak mereplikasi pola LR: pada ITK-11 sqrt, M3−M1 mean −8,31 pp (4/0/7), sementara M4−M2 +0,82 pp (7/0/4). Di ITK-9 LOSO, M3−M1 −5,08 pp (6/0/3) dan M4−M2 +0,46 pp (5/0/4). Efek sangat tergantung classifier dan sesi.

### L04 dan kontrol `max_features=1.0`

Audit `rfsa-20261227-01` menyatakan:

- σz median L04 pada V = 7,647 mm; P95 = 11,339 mm. Metadata `std_median_mm` = 8,008 mm, tetapi menggunakan domain/dukungan berbeda dan bukan nilai fitur A3.
- Pada fold LOSO-9, median train all = 1,884 mm; L04−train = +5,762 mm; Wasserstein-1 = 5,650 mm. Pergeseran juga ada dalam dua kelas serta seluruh delapan kombinasi kelas×kuartil h yang dilaporkan.
- **LR A+ M3/H1**, OLD→OLD, ITK9-LOSO: IoU 80,92%, recall 81,54%. Pembanding **LR M1/H0**: 86,62% / 93,44%. Jadi penambahan σz menurunkan IoU sekitar 5,70 pp dan recall sekitar 11,90 pp pada L04.
- **RF A+ M3**, sqrt: IoU 17,21%, recall 18,20%. Dengan `max_features=1.0`: IoU 16,03%, recall 17,17%. RF M1 sqrt sebagai konteks: 84,84% / 90,88%. Degradasi M3 jauh lebih ekstrem pada RF daripada pada LR. Perubahan `max_features` tidak memulihkan recall.
- L04 menjadi titik transisi banyak TP→FN pada strata σz tinggi. Hubungan distribusi dan kesalahan bersifat observasional; hasil ini tidak membuktikan pergeseran σz menyebabkan degradasi pada LR atau RF.
- Non-pothole L04 juga memiliki P95 σz 11,546 mm, lebih tinggi daripada pothole 10,517 mm. Maka σz tinggi bukan penanda spesifik lubang.
- L01 memiliki shift Wasserstein sekitar 3,078 mm, tetapi recall RF M3/M1 93,90%/97,61%. Perbedaan ini menunjukkan distribusi σz saja tidak cukup menerangkan performa.
- Analisis “tanpa L04” di `influence.csv` hanya melepas satu baris skor tanpa refit. Contoh RF ITK11 sqrt M3−M1 berubah mean −8,31 menjadi −2,26 pp; M4−M2 +0,82 menjadi +2,09 pp. Ini analisis sensitivitas agregasi, bukan eksperimen pelatihan ulang tanpa L04.
- GROUP-8 menahan L10 dan L12 bersama sebagai skenario sensitivitas konservatif. Mahasiswa mengonfirmasi dua sesi itu adalah lubang fisik berbeda. GROUP-8 tidak menjadi bukti bahwa keduanya lubang yang sama.

### Apa yang diketahui tentang distribusi dan peran σz

A3 mendefinisikan σz sebagai simpangan baku populasi (`ddof=0`) bacaan kedalaman finite positif per piksel pada stack terdaftar, dengan dukungan minimum `max(3, ceil(T/2))`. Pilot menunjukkan distribusi per sesi berbeda; L04 menonjol dan σz tinggi dapat muncul pada permukaan non-lubang. A3 menemukan efek kecil pada LR dan degradasi M3 pada RF.

**Interpretasi yang didukung:** σz layak diperlakukan sebagai kandidat fitur tambahan dan sebagai diagnostik kualitas pengukuran. Bukti pilot belum cukup menyatakan σz meningkatkan segmentasi secara konsisten atau hanya mengukur kualitas sensor. Kedua peran tersebut tidak saling eksklusif.

## Jawaban sintesis dan batas inferensi

1. Pilot belum menunjukkan peningkatan konsisten dari geometri lokal setelah h. Dua kontras LR pada 11 sesi negatif rata-rata kecil, sedangkan Fan dan sebagian kondisi anotasi berbeda arah.
2. σz memberi kenaikan LR rata-rata kecil pada dua kontras ITK-11, dengan median nol dan hasil lintas sesi campuran. Di L04, penambahan σz menurunkan LR sekitar 5,70 pp IoU, sedangkan penurunan RF M3 jauh lebih ekstrem. Tidak ada inferensi sebab-akibat.
3. Kualitas bidang adalah faktor metodologis besar; A2 menunjukkan perubahan representasi menggeser IoU belasan pp. Kualitas anotasi juga berdampak, terutama L10/L12/L14.
4. Pilot tidak menjawab estimasi pada populasi lubang ITK, generalisasi antar lubang fisik, akurasi Hfisik, atau manfaat fitur pada protokol utama yang belum dibekukan.
5. Jika M1 atau baseline mengungguli M2–M4 pada pengambilan utama, kontribusi tetap dapat berupa evaluasi faktorial yang terkontrol, ukuran efek dan konsistensi per lubang, karakterisasi kegagalan bidang/anotasi, dan bukti bahwa fitur tambahan tidak memberi manfaat pada kondisi penelitian. Jangan menjanjikan peningkatan.

## Sumber

Angka detail dan CSV per unit: `experiments/a3_uncertainty/runs/a3-itk-01/`; `experiments/rf_a_plus/rfap-20261227-01/`; `experiments/rf_sigma_audit/rfsa-20261227-01/`; `experiments/itk9_annotation_audit/runs/itk9-02/`; laporan A1–A2 dan A1.3. Lihat juga `EXPERIMENT-INVENTORY.md` untuk protokol dan batas masing-masing.
