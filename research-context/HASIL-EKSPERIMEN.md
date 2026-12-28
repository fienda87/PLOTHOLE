# HASIL-EKSPERIMEN

> Diperbarui: 2026-12-25. Sumber: artefak di `data/` (JSON/CSV), `arsip/`, `predictions/`, `experiments/`, catatan vault Putaran 1–50. Semua angka disalin dari artefak; tidak ada angka karangan. Kesalahan (err) = galat relatif terhadap nilai acuan (negatif = taksiran kurang), kecuali dinyatakan lain.
>
> **Label status**: `TIDAK BERLAKU` = eksperimen era estimasi volume/dimensi (arah lama, digugurkan 17 Des 2026); disimpan hanya sebagai bukti angka tabel lama. `TERVALIDASI` = dipakai keputusan beku. `EKSPLORATIF` = indikatif, tanpa artefak tersimpan. `PILOT_FINDING` = hasil uji pendahuluan, belum final.

## 0. Konteks penting sebelum membaca

Arah penelitian berpindah 16–17 Des 2026 dari **estimasi dimensi & volume** ke **segmentasi biner 3D per titik**. Akibatnya: semua eksperimen volume (B0, B1, E1, fill_test, noise_*, shape_test, depth_sweep, e3_cell_thole) berstatus `TIDAK BERLAKU` untuk naskah sekarang. Eksperimen yang relevan untuk arah baru: E2 (karakterisasi sensor, `TERVALIDASI`), uji asap eksternal Fan (`EKSPLORATIF`), audit pilot 24 Des (`PILOT_FINDING`). **Belum ada hasil ablasi (IoU/F1 varian A–D) pada data utama** — eksperimen metode dihentikan sementara 24 Des, fokus akuisisi data.

## 1. Pra-registrasi (belum dijalankan)

- **`predictions/2026-11-28-sigma0-shapes.md`** — pra-registrasi bentuk lubang σ=0 (era volume).
- **`predictions/2026-12-09-bab3-n-preset.md`** (9 Des) — aturan tetap memilih jumlah frame median N (kandidat 1/5/15/30; syarat |median(N)−median(30)| ≤ 5% dan galat baku median ≤ 0,5 mm) dan preset depth (DEFAULT/HIGH_DENSITY/HIGH_ACCURACY; syarat valid_ratio ≥ 0,9, |bias| ≤ 0,5 mm). Ambang 5% = turunan anggaran galat volume 15%/3; ambang 0,5 mm = 2,5% dari h̄ 20 mm (logika era volume). **Status: belum dijalankan; D1/D2 belum terjawab.** Pilot E2 12 Des tidak bisa menjawab D1/D2 (valid_ratio semua < 0,9).

## 2. Selftest + OFAT sintetis era volume (`TIDAK BERLAKU`)

- **Selftest `pothole.py`**: lubang sintetis tutup bola a=50 mm, h=40 mm, volume analitik 190,6 cm³ (`run_meta.json` 2026-11-28, commit `b5ce9fa`, dirty; baseline voxel 2 mm, cell 2 mm, tau 5 mm, t_hole 5 mm, fill R2, SOR k=20 std=2,0, RANSAC 2000 iter seed 0, orientasi view_origin).
- **Sweep OFAT** (`data/sweep_*.csv`, sintetis, noise 2,71 mm):
  - `sweep_cell.csv` (cell 1→10 mm): coverage 0,109→1,0 (baru penuh di cell ≥5 mm); volume 189,3→187,6 cm³ (err vs GT −1,59%…+0,06%); cell 5 mm = basis.
  - `sweep_voxel.csv` (voxel 2→20 mm): coverage 0,995→0,026; volume 189,1→184,3 cm³; err_vs_gt 0,81%…3,31%.
  - `sweep_ransac.csv` (thresh 2→20 mm): volume stabil 189,2–189,3 cm³, err_vs_gt 0,66–0,71%.
- **`e1_extended.json`** (noise 1→20 mm, a=50, h=40, v_true 190,59 cm³): err volume −0,77% → +135,0%; kedalaman taksir 41,0 → 86,8 mm (true 40); panjang 98,0 → 227,0 mm; coverage 0,381 → 0,669; `contamin` 0,22% → 99,7% (bidang referensi "lulus" ke dasar cekungan pada derau besar); plane_rms 0,95 → 2,91 mm. Bagian `geometry`: sphere_cap −0,77%; sphere_cap_tilt −1,21%.
- Temuan lintas OFAT: derau >5 mm merusak segala hal (bidang referensi, ROI, dimensi); cakupan sel bergantung pengisian R2; `contamin` menjadi indikator kegagalan bidang.

## 3. E1c pengisian sel kosong (`fill_test.csv`, `b0_summary.json`, `TIDAK BERLAKU`)

36 baris (3 kondisi kehilangan × voxel {2,5,10} mm × cell {1,2,5,10} mm). Ringkasan kunci (voxel 2 mm, cell 2 mm, dari `b0_summary.json`):

| Kondisi | coverage | err_fill | err_excl | err_lin |
|---|---|---|---|---|
| full | 0,995 | −0,20% | −0,76% | −0,20% |
| half_missing | 0,915 | −0,69% | −10,34% | −6,45% |
| center_missing | 0,836 | −1,69% | −24,70% | −1,77% |

- Pengisian nearest (`fill R2`) dan interpolasi linear jauh lebih baik daripada membuang sel kosong. err_excl terburuk −97,87% (voxel 10, cell 1, center_missing); err_fill terburuk +2,42% (voxel 10, cell 10, half_missing).
- **Konflik dokumentasi**: README menyebut "R1 maks 97,9% / median 50,2%; R2 maks 3,1% / median 0,8%" — CSV regenerasi (15 Des, hash identik `717c2fbd`) memberi maks |R2| 2,42%; angka 3,1% kemungkinan dari versi pra-regenerasi. Jangan kutip 3,1% tanpa cek ulang.
- **Repro 15 Des** (`arsip/repro_all.py`): 36 baris regenerasi identik dengan hash lama (`717c2fbd…`); `arsip/README.md` menyatakan kode arsip tidak dipakai untuk Bab III/IV aktif.

## 4. B0/B1 sensitivitas parameter sintetis (`TIDAK BERLAKU`)

`diag_shallow.json` (28 Nov, bootstrap n=30) + `b1_rerun.json` (rerun 9 Des, n=30; berisi literal `NaN` — parser JSON ketat gagal membaca):

- **Scan ukuran lubang × derau** (cell 2 mm; err volume):

| h (mm) | noise 0 | noise 2 | noise 5 |
|---|---|---|---|
| 40 | −1,25% | −1,11% | +1,12% |
| 20 | −6,54% | −6,23% | −5,86% (IQR lebar) |
| 10 | **gagal 100%** (lubang tak terdeteksi; err −1,0 sentinel) | median −63,6% (bimodal) | −24,2% |

- **Scan t_hole** (h=40, noise 5, n=10): t_hole 2 mm err +27,9% (fail_rate tinggi); 3 mm +9,1%; 5 mm +1,2%; 8 mm −2,6%; 10 mm −5,2%; 15 mm −12,1%. Versi `b1_rerun` (n=10): 0,560/0,095/0,015/−0,022/−0,048/−0,120 (median). Arah konsisten: t_hole kecil over-estimate, besar under-estimate.
- **Scan tau (ambang RANSAC)** (h=10, noise 0, n=10): tau 3 mm err −26,2%; tau 5/8/12 mm gagal 100% (bidang menelan lubang; plane_rms 0,63–1,65 mm).
- **Cylinder dengan/tanpa dinding** (`cyl_nowall`): berdinding err median +1,46%, tanpa dinding +6,19% (h=10 mm sulit tanpa tepi tegak).
- Temuan: lubang dangkal (<10–20 mm) pada derau OAK-D sulit untuk metode ambang volume; dasar keputusan era itu sudah tidak relevan, tapi pola "bidang RANSAC jatuh ke dasar cekungan" tetap berulang pada data nyata pilot (lihat §8).

## 5. Derau & skala (`noise_ablation`, `noise_scaling`, `orientation_origin`, `depth_sweep`, `shape_test`; `TIDAK BERLAKU`)

- **`noise_ablation.json`** (ROI/area lubang taksir vs true 1859,4; varian pipeline ambang era volume; n=5 seed):

| noise (mm) | err eC | pair_C−B |
|---|---|---|
| 1 | −0,11% | +0,38% |
| 2 | +1,33% | +2,11% |
| 5 | +10,66% | +13,33% |
| 10 | +47,16% | +48,70% |
| 20 | +160,59% | +162,48% |

  (eA/eB/eD tersedia di file; err area membesar ~kuadratik dengan derau.)
- **`noise_scaling.json`** (err volume): a=150 h=15: −10,4% @2 mm, −8,6% @5 mm; a=100 h=10: **−99,8% @2 mm** (lubang hilang), −16,8% @5 mm. Geometri besar-dangkal gagal duluan.
- **`orientation_origin.json`** (validasi orientasi `view_origin` vs ekor; 12 kombinasi a/h/noise × 2 seed): semua `ok_o=true` dengan view_origin; metode ekor gagal 1/12 (a=100 h=10 noise 1 seed 0: v_tail=0). Perbaikan view_origin terverifikasi di file ini. **Peringatan**: blok `orientation` di `noise_scaling.json` memuat hasil SEBELUM perbaikan (v_origin 2,10e-6, ok=false) — jangan mengutip blok itu.
- **`depth_sweep.json`** (a=100, v_true; n=5): h=40: err +0,23% @1 mm, +3,46% @2 mm, +65,5% @5 mm, +407% @10 mm. h=20: −0,41% @1 mm, +5,71% @2 mm (sisanya di file).
- **`shape_test.json`** (silinder r=50): err volume −2,4%…+6,9% (h 10–40 mm, noise 0–2 mm); roi_median 1985–2430 vs expected 1963,5 sel.

## 6. E3 cell × t_hole (`e3_cell_thole.csv`, warisan volume, `TIDAK BERLAKU`)

24 baris (cell {2,5,10,20} mm × t_hole {2,3,5,8,10,15} mm; sintetis a=50 h=40, v_true 190,6 cm³, CAM (0,0,1,5)). Pilihan utama: cell 2/t_hole 5 err −0,58% (konsisten B0). Cakupan hanya penuh (1,0) untuk cell ≥5 mm; cell 2 mm coverage 0,35–0,38 → bergantung pengisian R2. ROI sel menyusut dengan t_hole (2010→1506 di cell 2; 25→13 di cell 20). err terburuk: cell 20/t_hole 15 −22,70%.

## 7. E2 karakterisasi sensor (`e2_sigma.py`, `e2_check.py` — `TERVALIDASI` untuk keputusan jarak)

- **Pilot 12 Des** (`e2_pilot_2026-12-12.json`, status `"pilot_bukan_final"`; folder sudah dihapus dari `data/`): z aktual 0,548/0,733/0,894 m; σ_median 5,10 / 11,28 / 10,31 mm — **tidak monoton**, melanggar gerbang `e2_check.py`; valid_ratio 0,825–0,876 (<0,9). Sweep σ per blok p∈{1,2,4,8,16,32}: mengecil dengan p (0,5 m: 5,10→3,43 mm; 0,7 m: 11,28→6,91 mm) karena rata-rata blok. Digantikan batch 14–19 Des.
- **E2 final 14 Des (batch 1 sah)**: σ 1 px = **2,05 mm @0,51 m / 2,71 mm @0,70 m / 6,49 mm @0,85 m**; drift −3/+15/+161 mm pada sesi berturut; σ_d 0,43–0,55 px; derau common-mode (σ(1 mm)/σ(10 mm) 0,90–0,96). Sesi `datar_0p70m_165557` (σ 2,71, drift −3 mm) sah; `170856` invalid (drift +14 mm, σ 4,79); `0p50m_165908` melanggar protokol 0,5 m (tanpa extended disparity); `171020` invalid (kamera bergerak, σ 46 mm); `0p90m_165944` σ 6,49 mm > t_hole 5 mm; `171056` invalid (σ 2,42 mm non-fisik, z 942 vs label 900 mm).
- **Keputusan beku dari E2**: jarak kerja lapangan ≤ 0,7 m (σ @0,85 m > t_hole 5 mm). Gerbang mutu di `capture.py` (commit `62c9c55`): drift > max(3σ, 5 mm) tolak; tilt > 8° peringatan.
- **Batch 18–19 Des** (12 sesi datar tambahan tanpa status formal): σ_median 1,35–6,38 mm umumnya; outlier: `023304` std 428,32 mm; `143732` z 1135 mm/std 41,25 mm; `143636` std 27,49 mm. 16 sesi datar belum berstatus — kelayakan UNKNOWN.

## 8. Pilot GT + audit 24 Des (`PILOT_FINDING`, belum final)

- **Pilot 11 sesi** (L01–L04, L06, L08–L10, L12–L14; detail per sesi di DATASET-ACQUISITION.md §7): dianotasi 24 Des (RGB-only, protokol v1). **Tidak ada file metrik hasil** dari data ini di repo.
- **Audit 24 Des** (catatan vault, bukan artefak repo): baseline RANSAC IoU **0,045–0,840** antarsesi; `H_ref` 22,7–105,2 mm; P95 residu 5,2–39,4 mm; `H_pred − H_ref`: L02 +49,5; L03 +15,0; L06 +7,2; L13 +3,8; L09 −34,3; L14 −69,4 mm; L01/L04/L08/L10/L12 ≈ 0.
- **Temuan utama**: (1) bidang RANSAC pada L03/L09/L14 jatuh di dasar cekungan (bukan kesalahan anotasi) → motivasi RANSAC periferal (kandidat A2); (2) outlier depth terkonsentrasi di tepi frame (x≈73–80, x≈1132–1139; piksel valid hingga 54–60 m) → motivasi margin validitas; (3) poligon L08/L09/L13/L14 menyentuh tepi frame → 2,4–9,4% piksel GT tidak valid dan 18–31% GT di luar margin validitas sementara.
- **Belum ada**: H_pred model, H_fisik, pengukuran mistar, verifikasi syarat kedalaman >2 cm.

## 9. Uji asap eksternal Fan dkk. (2019) — 20 Des (`EKSPLORATIF`, stdout saja)

`uji_eksternal.py`, dataset `ruirangerfan/stereo_pothole_datasets` (20 frame ≈ 6 lubang H1–H6; z ~0,4–0,66 m; lebar bbox 200–300 px; margin 150 px; subsample 40.000). **Tidak ada output tersimpan; angka berikut dari stdout yang dicatat di vault — indikatif, bukan hasil penelitian:**

| Varian | LOFO IoU | Presisi | Recall |
|---|---|---|---|
| baseline | 0,763 | 0,982 | 0,774 |
| A (h) | 0,801 | — | — |
| B (h,θ) | 0,827 | — | — |
| C (h,θ,κ) | 0,831 | — | — |
| D (h,θ,κ,R) | 0,835 | 0,933 | 0,888 |

LODO (antar dataset): A 0,793; B 0,623; C 0,622; D 0,635; B−A −0,169 CI [−0,333; −0,038]; D−C +0,013 [+0,005; +0,022]; Spearman ρ(κ,R) 0,83. Interpretasi tercatat: penambahan fitur menaikkan LOFO pada data eksternal; generalisasi antardataset menurun saat menambah θ; κ dan R berkorelasi kuat. Kompatibilitas label/depth dataset Fan belum diverifikasi formal — jangan anggap angka ini sebagai klaim.

## 10. A1 Random Forest — 20–25 Des (`PILOT`, dihentikan)

`experiments/a1_random_forest/`: config + `run_experiment.py` + cache fitur `.npz`/`.json` per sesi (L01–L14, 25 Des 13:58–14:00; V=597.600 px/sesi; GT px: L01 205.833; L02 164.943; L03 186.139; L04 202.384; L06 101.187; L08 372.690 (luar eval 30,9%); L09 617.983 (21,4%); L10 154.732; L12 183.630; L13 435.658 (18,4%); L14 374.867 (25,4%)) + `log.txt` tahap cache. **Tidak ada hasil model (IoU/F1/LOFO/permutation importance) tersimpan.** Eksperimen dihentikan sementara 24 Des (keputusan mahasiswa, fokus akuisisi data).

## 11. Alat kendali mutu angka naskah

- **`klaim-angka.json`** (versi 2026-12-09): daftar putih angka yang boleh muncul di Bab III; entri tanpa sumber ditolak `check_angka.py`. Contoh entri: 640/480 px; baseline 75 mm; FOV 73°; f=432 px (turunan 640 px); σ disparitas 7,7 mm @0,5 m, 15,1 mm @0,7 m, 30,9 mm @0,9 m (z²/(f·B), 1 px). **Versi ini era volume — perlu penyegaran setelah pivot.**
- **`cross_verify_report.json`**: verifikasi 14 paper pool ke Crossref; 12 high, 2 low ("possible phantom citation": YOLOv8 enhanced pothole; ML/CV pothole detection) — kedua kandidat itu tidak dipakai di naskah.
- **`figures/captions.json` + 4 PNG**: caption figur naskah.

## 12. Ringkasan temuan yang masih relevan untuk arah baru

1. Derau OAK-D Lite pada jarak kerja 0,7 m: σ ≈ 2,71 mm (1 px), common-mode, naik kuadratik dengan jarak (E2 `TERVALIDASI`).
2. Ambang kedalaman 5 mm (t_hole) berada di kisaran 2σ derau @0,7 m → keputusan di dekat batas fisik sensor; lubang <20 mm berisiko.
3. Kegagalan bidang RANSAC mengikuti pola yang sama pada sintetis era volume (contamin naik, lubang hilang) dan data pilot nyata (bidang jatuh ke dasar cekungan) → prioritas perbaikan A2.
4. Artefak depth di tepi frame nyata dan terukur → margin validitas perlu finalisasi.
5. Indikasi (EKSPLORATIF, data eksternal): urutan A<B<C<D pada LOFO; κ–R berkorelasi 0,83 → ablasi D vs C mungkin kecil.
6. Tidak ada hasil ablasi pada data utama; semua pertanyaan RQ1/RQ2 belum terjawab.

## 13. Kegagalan yang tidak boleh hilang

- Pilot E2 12 Des: σ tidak monoton → dibuang, diganti 14–19 Des.
- Batch 2 E2 (14 Des 17:10): kamera bergerak (drift +161 mm, σ 46 mm) → invalid.
- `datar_0p70m_125809` (24 Des): tilt bidang 8,8° + RGB berisi lubang → dibuang (salah label `datar_`).
- L05, L07 dihapus (blur); L15 dikembalikan lalu dihapus.
- τ ≥ 5 mm menghapus lubang h=10 mm pada sintetis (fail 100%).
- A1 Random Forest: terhenti di tahap cache, tanpa hasil — jangan klaim apa pun tentang RF.

## 14. Lokasi artefak

- `data/`: semua JSON/CSV di atas + `tabulate.py`.
- `arsip/`: skrip eksperimen era volume + README (15 Des) + `pipeline_colab.ipynb` (lama, tidak dijalankan ulang).
- `predictions/`, `experiments/a1_random_forest/`, `figures/`.
- Catatan pengambilan angka: `b1_rerun.json` berisi literal `NaN` (bukan JSON valid); blok `orientation` di `noise_scaling.json` usang (pakai `orientation_origin.json`); README "R2 maks 3,1%" tidak cocok dengan CSV regenerasi (2,42%).
