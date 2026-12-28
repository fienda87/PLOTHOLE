# Kontrak Konseptual Metodologi A+

**Status: usulan pembekuan untuk persetujuan mahasiswa dan pembimbing.** Kontrak ini mengunci pertanyaan, faktor model, kontras dan prinsip evaluasi; angka yang masih terbuka dicatat terpisah di `PARAMETER-DECISION-REGISTER.md`.

## Tujuan dan batas

Menguji kontribusi dua kelompok fitur terhadap segmentasi biner lubang jalan per titik dari OAK-D Lite: geometri lokal setelah kedalaman relatif tersedia, dan variasi temporal kedalaman setelah fitur dasar/geometri tersedia. Semua model utama menggunakan regresi logistik linear. Penelitian tidak menjanjikan bahwa fitur tambahan menaikkan performa.

## Konfigurasi A+ utama

| Kode | Fitur | Interpretasi |
|---|---|---|
| M1 | h | Kedalaman relatif dasar. |
| M2 | h, θ, κ, R | Kedalaman relatif + kelompok geometri lokal. |
| M3 | h, σz | Kedalaman relatif + variasi temporal. |
| M4 | h, θ, κ, R, σz | Kedua kelompok tambahan bersama fitur dasar. |

Baseline geometris B terpisah dari M1–M4. B tidak mengganti M1 dan tidak masuk ke empat kontras faktorial. Random Forest, bila dipertahankan, hanya analisis sensitivitas yang dilaporkan terpisah.

## Kontras utama

| RQ | Kontras | Pertanyaan |
|---|---|---|
| RQ1 | M2−M1 | Apakah geometri lokal menambah performa setelah h? |
| RQ1 | M4−M3 | Apakah geometri lokal menambah performa ketika σz tersedia? |
| RQ2 | M3−M1 | Apakah σz menambah performa setelah h? |
| RQ2 | M4−M2 | Apakah σz menambah performa ketika geometri lokal tersedia? |

Tanda positif berarti metrik model pertama pada selisih lebih tinggi menurut urutan di tabel. Laporkan selisih per lubang, mean dan median, jumlah naik/seri/turun serta interval ketidakpastian. Jangan simpulkan signifikansi dari banyaknya piksel.

## Unit dan validasi

- Unit evaluasi/inferensi adalah lubang fisik; seluruh sesi/rekaman lubang yang sama berada pada satu grup.
- Evaluasi utama memakai nested leave-one-hole-out: outer fold menahan satu lubang; semua rekamannya tidak masuk training maupun pemilihan parameter. Inner fold memilih hanya parameter yang memang ditetapkan untuk validasi dalam.
- Lubang pilot/pengembangan dan lubang uji pendahuluan 3–5 unit di luar sampel utama tidak masuk outer fold utama.
- Jika jumlah lubang yang layak tidak mencukupi, laporkan hasil sebagai terbatas/eksploratif; jangan mengubah unit menjadi sesi tanpa persetujuan.

## Prinsip pelatihan dan domain

1. M1–M4 memakai data/sesi, pembagian fold, domain evaluasi dan indeks sampel latih identik pada setiap fold.
2. `Vdepth` dan `Veval` ditentukan tanpa melihat label/skor test dan disamakan antar-model. Coverage dan imputasi tetap dilaporkan.
3. Standardisasi fitur dan imputasi σz dipelajari hanya dari data train fold. Pada nested CV, statistik inner validation hanya memakai inner-training set.
4. Ambang probabilitas LR primer tetap p≥0,5. Threshold terpilih hanya analisis sekunder bila disetujui dan dipilih dari inner data saja.
5. Outer test hanya dipakai untuk evaluasi akhir fold. Tidak ada pemilihan parameter, sesi, domain, anotasi atau konfigurasi memakai skor outer test.
6. Sampel latih deterministik dan sama antar-M1–M4. Unit/cap sampling masih terbuka dan harus ditetapkan sebelum data utama.

## Metrik dan pelaporan

- **Primer yang direkomendasikan:** IoU kelas lubang makro per lubang.
- **Pendamping:** F1 makro per lubang, precision, recall, AP untuk model probabilistik, IoU mikro, coverage Vdepth/Veval dan proporsi imputasi.
- Laporkan confusion dan aturan undefined. Prediksi kosong dengan GT positif memberi IoU/F1/recall nol; precision undefined. AP tidak tersedia bagi baseline yang hanya menghasilkan mask biner tanpa skor kontinu.
- Bootstrap dilakukan pada unit lubang, bukan piksel. Metode CI dan jumlah resample dipra-spesifikasi.
- Hasil nol/negatif valid. Kontribusi bisa berupa estimasi manfaat yang terkontrol, termasuk bukti manfaat kecil/tidak konsisten.

## Hal yang bukan bagian kontrak konseptual

Nilai N frame, voxel, ukuran window, minimum tetangga, B2, ambang RANSAC, threshold baseline, α final, cap sampling, target N, E3, Hfisik, GUI dan RF tidak dibekukan oleh dokumen ini. Ikuti register parameter dan keputusan pembimbing.

## Crosswalk nama run historis

A3: H0→M1, D0→M2, H1→M3, D1→M4. A2: M1=baseline, M2=LR(h), M3=LR(h+θ+κ+R), sehingga angka indeks A2 bukan indeks A+. A1 memakai E2/E3 untuk LR h/full; A1.3 memakai A/B/C/D bertingkat. RF A+ memakai fitur A+ dengan classifier RF.
