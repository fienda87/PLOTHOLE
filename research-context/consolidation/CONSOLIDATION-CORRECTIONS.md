# Koreksi Konsolidasi dan Audit Silang

Diperbarui 2026-12-28. Audit memakai Markdown proposal modular, report/config/CSV/JSON yang dirujuk, dan source code terkait. Tidak ada training, inferensi ulang, ekstraksi fitur, atau pembukaan cache point cloud. Perhitungan hanya membaca CSV/JSON yang sudah tersedia.

## Koreksi faktual

| Temuan lama | Koreksi | Sumber utama |
|---|---|---|
| EVIDENCE-SYNTHESIS pernah menyebut “LR M3” L04 IoU 17,21%, recall 18,20%. | Angka itu milik **RF M3 sqrt**, bukan LR. LR A+ M3/H1 OLD→OLD ITK9-LOSO: IoU 80,916% dan recall 81,537%. | `itk9_annotation_audit/runs/itk9-02/metrics_per_session.csv`, filter split=LOSO-9, L04, experiment=A3, train/test OLD, cell=OO, model=H1. Angka RF: `rf_sigma_audit/rfsa-20261227-01/metrics_per_session.csv`, schema=ITK9-LOSO, L04, RF M3 sqrt/all. |
| Pengaruh L04 pada LR tidak dicantumkan dengan baseline LR yang benar. | LR M1/H0: 86,618% IoU / 93,435% recall. LR M3/H1: 80,916% / 81,537%. Penambahan σz pada L04 mengurangi IoU 5,702 pp dan recall 11,899 pp. | CSV audit ITK-9 yang sama; A3 `metrics_per_session.csv` sebagai kontrol 11 sesi. |
| L04 RF M3 ditafsirkan tanpa angka M1 pada classifier yang sama. | RF M1 sqrt: 84,836% IoU / 90,878% recall. RF M3 sqrt: 17,208% / 18,196%. RF M3 all: 16,028% / 17,169%. Penurunan akibat penambahan σz jauh lebih ekstrem pada RF daripada LR. | `rf_sigma_audit/rfsa-20261227-01/metrics_per_session.csv`, `validation_L04.json`; audit ITK-9 CSV untuk LR. |
| A2 M1–M3 berpotensi disamakan dengan indeks A+ M1–M3. | A2 M1=baseline h>5mm; A2 M2=LR(h); A2 M3=LR(h,θ,κ,R). A2 tidak memiliki LR(h,σz). | `experiments/a2_adaptive_surface/config.json`, `report.md`, `results/summary.csv`. |
| P1−P0 A2 ditulis hanya sebagai mean improvement. | Pada A2-M1 baseline, mean +13,817 pp tetapi median +1,928 pp, menang/kalah/seri 7/4/0. Δ L03 +52,602 pp; L14 +66,890 pp; L01 +23,517 pp. | `results/surface_comparisons.csv`, kolom `per_unit_delta_pp`. |
| Nilai C A2 bisa terbaca sebagai kandidat final. | A2-M1 C mean IoU 0,679602 (67,96%), median 0,644452; P1 mean 0,601916 (60,19%), median 0,614824. P1−C mean −7,769 pp; C unggul skor pilot, tetapi konfigurasi mengubah banyak faktor dan bukan metode final otomatis. | `results/summary.csv`, `results/surface_comparisons.csv`, `report.md`. |
| “Tanpa L04” bisa dianggap pelatihan ulang. | `influence.csv`/tabel leave-one-unit-out melepas satu skor OOF dari agregat tanpa refit. Nilainya berbeda dari eksperimen melatih ulang tanpa L04. | `rf_sigma_audit/rfsa-20261227-01/report.md`, `influence.csv`; lihat catatan eksplisit laporan. |

## Crosswalk nama model

| A+ | A1 | A1.3 | A2 | A3 | RF A+ / rfsa |
|---|---|---|---|---|---|
| M1: LR(h) | E2 LR(h) | A LR(h) | **M2 LR(h)** | H0 | M1 RF(h) untuk RF run |
| M2: LR(h,θ,κ,R) | E3 LR penuh | D LR penuh | **M3 LR(h,θ,κ,R)** | D0 | M2 RF penuh |
| M3: LR(h,σz) | — | — | — | H1 | M3 RF(h,σz) |
| M4: LR(h,θ,κ,R,σz) | — | — | — | D1 | M4 RF penuh + σz |
| Baseline terpisah | E1 | E1 | **M1 A2** | G0 | tidak termasuk kontras model LR |

A1 RF E4/E5 adalah RF(h)/RF(geometri penuh), bukan A+ M4. A1.3 B/C adalah ablasi parsial, bukan M2/M3 A+. Laporan lintas eksperimen wajib menyebut nama metode lengkap, classifier, fitur, split dan label.

## Audit beda kondisi evaluasi

- **ITK-11-LOSO:** 11 sesi, label OLD untuk A1/A3/RF A+. Unit lipatan sesi, bukan lubang fisik yang sudah diverifikasi.
- **ITK-9-LOSO:** subset 9 sesi, anotasi OLD/AI; pada OO model dilatih OLD dan dinilai OLD. OA/AO/AA mengubah acuan dan/atau label training.
- **GROUP-8:** split sensitivitas yang menahan L10+L12 bersama. Mahasiswa mengonfirmasi dua lubang fisik berbeda; ini bukan mapping fisik.
- **Fan-LOGO / transfer:** dataset, sensor, jarak, anotasi dan unit berbeda. Hasil eksploratif, tidak digabung dengan ITK.
- **Threshold tetap:** A+ primer menggunakan p≥0,5. A1.3 threshold train-selected/ORACLE dan A3 G1/G2 merupakan analisis berbeda; A3 G2 `α` adalah bobot penyesuaian ambang σz, bukan α regularisasi logistik.
- **Agregasi:** IoU per sesi/per kelompok/per lubang adalah unit makro. IoU mikro menggabungkan TP/FP/FN titik. Jangan menyebut “mean per group” tanpa bobot sesi/kelompok.

## Ketidaksesuaian proposal, pilot, dan source

1. Proposal Bab III menetapkan B2 periferal, dua refit global, SOR k=20/std=2, voxel 2/5mm dipilih pada inner, refit threshold 5mm tetap. `features.py` default masih memanggil preprocessing/RANSAC dari jalur produksi tanpa B2 proposal yang sama; kode produksi perlu diimplementasikan setelah disetujui.
2. Proposal menetapkan `Vdepth`, `Veval`, σz dengan dukungan `max(3,ceil(T/2))`, imputasi dan standardisasi fold-local. A3 mendukung σz/support/imputasi pada eksperimen, tetapi `segment.py` belum menjadi runner A+ nested LOHO.
3. Proposal menyatakan drift tiga kali simpangan baku posisi pusat dengan lantai 5mm. `capture.py` membandingkan median ROI pusat frame akhir dan awal; σ aktual adalah median simpangan baku temporal piksel pada ROI pusat. Definisi σ proposal dan implementasi perlu disamakan.
4. Proposal menetapkan α=0,01 pada mean-loss dan tanpa penalti intersep. `segment.py::fit_logistic` memakai sum-loss dengan penalty L2 0,01, juga tanpa penalti intersep. Ini tidak ekuivalen.
5. Proposal menetapkan W=31/minimum 200 sebagai acuan dan menyebut kandidat diuji inner; rentang kandidat tidak dicantumkan. Pilot A1/A3/A+ menggunakan 31/200; kode default sama.
6. Proposal satu sesi utama per lubang, target 20–30 dan minimum awal 10. Pilot hanya 11 sesi dan identitas fisik saat itu belum terverifikasi; eksperimen tidak mewakili rencana nested utama.

## Status audit

Koreksi di atas diterapkan pada `EVIDENCE-SYNTHESIS.md`, `EXPERIMENT-INVENTORY.md`, dan `CURRENT-STATE-PROPOSED.md`. `CURRENT-STATE.md`, Bab I–III, kode, data, label, cache dan output run tidak diubah. Ketidakpastian yang tidak didukung artefak ditandai sebagai belum terverifikasi di register parameter.
