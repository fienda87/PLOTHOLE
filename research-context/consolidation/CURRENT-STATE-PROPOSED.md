# Usulan CURRENT-STATE — A+ setelah Konsolidasi

**Status: usulan, bukan pengganti `research-context/CURRENT-STATE.md`.** Disusun 2026-12-28 dari laporan eksperimen terbaru dan kode yang tersedia. Tidak ada persetujuan metodologi yang diasumsikan.

## Arah penelitian

Penelitian menguji segmentasi biner lubang jalan per titik dari depth map OAK-D Lite yang diproyeksikan ke koordinat tiga dimensi. Regresi logistik menjadi model utama yang diusulkan. Rancangan A+ membandingkan:

| Model | Fitur |
|---|---|
| M1 | h |
| M2 | h, θ, κ, R |
| M3 | h, σz |
| M4 | h, θ, κ, R, σz |

Kontras RQ1: M2−M1 dan M4−M3. Kontras RQ2: M3−M1 dan M4−M2. IoU dan F1 makro per lubang fisik disarankan sebagai metrik utama. RF, Fan, diagnosis distribusi σz, GROUP-8 dan stress test tetap eksploratif kecuali pembimbing menetapkan lain.

Pemetaan nama antar-run berbeda. A2 memakai M1=baseline h>5mm, M2=LR(h), M3=LR(h,θ,κ,R); indeks A2 bukan indeks model A+. A3 memakai H0=LR(h), D0=LR(h,θ,κ,R), H1=LR(h,σz), D1=LR(h,θ,κ,R,σz), yang masing-masing dipetakan ke A+ M1/M2/M3/M4. RF A+ memakai nama M1–M4 dengan fitur yang sama tetapi classifier RF. Lihat crosswalk lengkap pada `CONSOLIDATION-CORRECTIONS.md`.

## Status bukti

- A1, A1.2, A1.3, A2, A3, audit anotasi ITK-9, RF A+, dan audit σz/RF memiliki laporan serta artefak. Semuanya memakai data pilot ITK yang tumpang tindih; beberapa juga memakai Fan.
- Belum ada eksperimen pada dataset utama dengan ID lubang fisik terverifikasi dan nested leave-one-hole-out final.
- Pilot A3 LR: M3−M1 mean +0,34 pp, median 0,00, 5/1/5 naik/seri/turun; M4−M2 +0,51 pp, median 0,00, 5/1/5. RQ1: M2−M1 −0,70 pp dan M4−M3 −0,53 pp mean.
- RF ITK-11 sqrt: M3−M1 −8,31 pp; `max_features=1.0` tidak memulihkan recall M3 di L04. RF bukan model primer.
- Pada L04 OLD→OLD ITK9-LOSO, LR M1/H0 IoU/recall 86,62%/93,44%; LR M3/H1 80,92%/81,54%. RF M3 sqrt 17,21%/18,20%; RF M3 all 16,03%/17,17%. σz menurunkan hasil kedua classifier di L04, jauh lebih ekstrem pada RF; hubungan sebab-akibat belum terbukti.
- L04 memiliki σz median 7,647 mm di V, dibanding median train 1,884 mm dalam LOSO-9. σz tinggi juga terjadi pada non-pothole; hubungan kausal dengan kegagalan belum terbukti.
- A2: pada A2-M1 yang merupakan baseline geometris, P1−P0 mean IoU +13,82 pp tetapi median +1,93 pp; kenaikan terkonsentrasi di L03/L14. Kontrol C robust planar 67,96% dibanding P1 60,19%, tetapi variabel berubah bersamaan sehingga C belum layak dipilih sebagai metode final.
- Audit OLD/AI memberi IoU makro 0,8403 pada domain evaluasi; AI belum diadjudikasi manusia. Mahasiswa mengonfirmasi L10 dan L12 merupakan lubang berbeda. GROUP-8 hanya sensitivitas.
- E2 mendukung jarak kerja ≤0,7 m sebagai kandidat dari uji permukaan datar. N frame, validity final, kemiringan mekanis dan E2 ulang belum final.

## Implementasi saat ini

- `segment.py` produksi menyediakan A–D (h; h+θ; h+θ+κ; h+θ+κ+R), bukan M1–M4; σz tidak ada pada jalur produksi.
- `lofo_eval` satu tingkat per grup folder/sesi, dengan cap 30.000 titik per grup. Helper `fit_variant` memakai cap 60.000. Nested LOHO berdasarkan ID lubang fisik belum tersedia.
- Run A1/A3/RF A+ memakai 10.000 titik per sesi, sampling deterministik terstratifikasi. Unit/cap final belum diputuskan.
- A3 menghitung σz populasi ddof=0 dari frame finite positif dengan dukungan `max(3,ceil(T/2))`; imputasi median dari sampel latih per fold. Jalur ini ada di kode eksperimen, belum produksi.
- Kode LR mengoptimalkan sum-loss + penalty L2 0,01 tanpa penalti intersep. Persamaan Bab II memakai mean-loss + α=0,01; kedua formulasi tidak ekuivalen jika n berubah.
- A1/A2/A3 memakai B2 periferal dan dua refit pada run eksperimen, tetapi jalur produksi belum sepenuhnya sama.

## Kesiapan metodologi

**Cukup jelas untuk dibahas pada seminar proposal:** arah segmentasi per titik, faktor A+ M1–M4, empat kontras, LR primer, evaluasi berpasangan, pembagian per lubang dan risiko leakage.

**Belum siap dibekukan tanpa keputusan atau uji pendahuluan:** regularisasi; unit sampling; N frame; SOP E2; sudut/drift; V/Veval; B2 dan kriteria bidang; ukuran jendela; jumlah lubang; runtime nested LOHO.

Proposal terbaru sudah memberi nilai kandidat untuk sebagian komponen, tetapi status kandidat tidak sama dengan pembekuan. Contohnya, proposal menyebut 15 fps, jarak 0,7 m, target 20–30 lubang, minimum awal 10, serta SOR k=20/std=2. Protokol E2, drift, domain, sampling, dan nilai yang perlu diuji tetap memerlukan keputusan atau uji pendahuluan.

**Implementasi eksperimen utama belum siap:** M1–M4+σz, nested LOHO fisik, imputasi fold-safe, domain eval sama, metrik/AP lengkap, manifest final dan verifikasi registrasi. Tutup celah ini sebelum eksperimen utama sesuai keputusan pembimbing.

## Klaim dan batas

Pilot memotivasi rancangan dan analisis kegagalan, bukan hasil utama. Belum ada bukti yang menjamin geometri lokal atau σz menaikkan IoU/F1. Jika M1 atau baseline unggul pada data utama, kontribusi tetap dapat berupa evaluasi ablation terkontrol, konsistensi per lubang dan kondisi saat fitur tambahan tidak memberi manfaat.

## Dokumen terkait

Lihat `EXPERIMENT-INVENTORY.md`, `EVIDENCE-SYNTHESIS.md`, `METHODOLOGY-FREEZE-MATRIX.md`, `IMPLEMENTATION-GAP-AUDIT.md`, dan `NEXT-ACTIONS.md`. Dokumen induk yang belum diperbarui: `../CURRENT-STATE.md`.
