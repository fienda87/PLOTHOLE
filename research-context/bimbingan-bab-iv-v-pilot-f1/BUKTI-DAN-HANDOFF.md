# Bukti dan Handoff Bab IV–V Pilot A+ r4.3

## Sumber primer

| Isi | Sumber | Dasar hitung |
|---|---|---|
| Kinerja per sesi | `Paket-4-Agen-ITK-v28/bukti-pilot/per_sesi.csv` | TP, FP, FN, TN, IoU, F1, presisi, sensitivitas, dan AP tersimpan per metode |
| Ringkasan makro | `bukti-pilot/ringkasan_model.csv` | Rerata nilai sesi yang terdefinisi; IoU mikro dihitung terpisah |
| Kontras berpasangan | `bukti-pilot/ringkasan_kontras.csv` dan `selisih_44_pasangan.csv` | Selisih nilai sebelum pembulatan × 100 pp |
| Protokol/coverage | `bukti-pilot/cakupan_dan_imputasi.csv` | Jumlah frame, titik Vdepth/Veval, cakupan label, drift, dan imputasi |
| Parameter terpilih | `bukti-pilot/parameter_terpilih.csv`, `validasi_18_kandidat.csv`, `validasi_9_ambang.csv` | Kandidat dan ambang terpilih per lipatan luar |
| Batas M1 | `bukti-pilot/folds/*/result.json` | Standardisasi train dan bobot tersimpan tiap fold |
| Galat wilayah | `bukti-pilot/galat_tepi.csv` | FP, FN, dan n per sesi, model, pita, dan wilayah |
| Peta/grafik | `bukti-pilot/segmentasi/*.png`, `skor_per_sesi.png`, `kontras_per_sesi.png` | Aset sumber dipakai apa adanya |

Run yang dibahas adalah A+ r4.3 `itk_r43_full01`. Ini bukan A3. Sebelas sesi menyediakan 303 bingkai, 55 baris per-sesi untuk lima metode, serta 44 pasangan pada empat kontras.

## Aturan ringkasan

- Rerata makro dihitung dari skor per sesi yang tersedia; IoU mikro menggabungkan confusion counts sebelum menghitung IoU.
- IoU, F1, dan sensitivitas memakai sebelas sesi per metode. Presisi memakai sepuluh sesi karena nilai prediksi kosong tidak terdefinisi.
- Δ = (skor model pertama − skor model kedua) × 100 pp, dihitung sebelum pembulatan.
- Kontras berurutan: M2−M1, M4−M3, M3−M1, dan M4−M2.
- Error wilayah = 100 × (FP + FN)/n. Selisih pada Tabel 4.10 adalah rerata tingkat galat model dikurangi tingkat galat baseline pada wilayah yang sama.
- Batas h ekuivalen M1 = μh − (b0/bh)sh. μh dan sh berasal dari standardizer data latih; b0 dan bh berasal dari bobot M1 pada fold terkait.

## Nilai silang utama

| Metode | IoU makro (%) | F1 makro (%) | Presisi makro (%) | Sensitivitas makro (%) | AP makro (%) | IoU mikro (%) |
|---|---:|---:|---:|---:|---:|---:|
| Baseline | 63,08 | 73,49 | 77,98 (n=10) | 77,86 | — | 57,55 |
| M1 | 61,63 | 72,25 | 78,99 (n=10) | 74,71 | 87,32 | 55,96 |
| M2 | 60,95 | 71,74 | 78,41 (n=10) | 74,19 | 86,85 | 55,52 |
| M3 | 61,62 | 72,25 | 78,88 (n=10) | 74,84 | 87,31 | 55,96 |
| M4 | 60,94 | 71,75 | 78,25 (n=10) | 74,39 | 86,84 | 55,54 |

| Kontras | Mean ΔIoU (pp) | Median ΔIoU (pp) | Mean ΔF1 (pp) | Median ΔF1 (pp) | Naik/seri/turun IoU | Naik/seri/turun F1 |
|---|---:|---:|---:|---:|---:|---:|
| M2−M1 | −0,6845 | −0,4683 | −0,5095 | −0,3575 | 2/1/8 | 2/1/8 |
| M4−M3 | −0,6797 | −0,4393 | −0,4971 | −0,3286 | 2/1/8 | 2/1/8 |
| M3−M1 | −0,0122 | +0,0005 | −0,0009 | +0,0005 | 6/1/4 | 6/1/4 |
| M4−M2 | −0,0074 | 0,0000 | +0,0115 | 0,0000 | 5/1/5 | 5/1/5 |

Seluruh sebelas sesi tetap dihitung, termasuk sesi dengan masker kosong. Cakupan label berada di bawah 95% pada L08, L09, L13, dan L14. Tidak ada H_fisik pada run ini dan analisis kedalaman maksimum A2 tidak masuk ke Bab IV–V revisi.

## Batas bukti dan handoff

- Pilot memakai unit luar berbasis sesi; identitas lubang fisik antarsesi belum diverifikasi.
- Empat sesi memiliki drift di atas calon batas 5 mm; sesi tidak dikeluarkan setelah melihat hasil.
- Semua lipatan memilih ambang baseline 10 mm, batas tertinggi dari kandidat 2–10 mm. Hasil tidak membuktikan optimum di luar ruang kandidat.
- Hasil tidak menguji area negatif khusus dan tidak membuktikan generalisasi antarruas.
- Evaluasi utama nested leave-one-hole-out tetap harus mengikuti Bab III setelah identitas lubang direkam sebelum pembagian data.
- Berkas terakit `BAB-IV-PILOT.md` dan `BAB-V-SEMENTARA.md` masih versi lama; instruksi pekerjaan ini melarang kompilasi baru.
