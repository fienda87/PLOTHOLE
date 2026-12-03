# skripsi-pothole

Pipeline estimasi dimensi & volume lubang jalan dari point cloud OAK-D Lite.
Angka acuan: **evaluasi akurasi** (dimensi + volume) dan **sensitivitas parameter** (OFAT).

## Isi
| File | Fungsi |
|---|---|
| `pothole.py` | pipeline: depth→cloud→SOR→voxel→RANSAC (2 pass)→ROI→OBB 2D→grid integration→metrik; + selftest + sweep OFAT |
| `capture.py` | akuisisi OAK-D Lite: N frame, median depth, K, std map, .ply |
| `fill_test.py` | uji bias aturan sel kosong (R1 exclude vs R2 nearest fill), GT kedalaman analitik |
| `data/` | data uji sintetis + CSV hasil sweep |

## Jalankan
```powershell
python pothole.py --selftest                      # 10 assert, volume analitik 190,6 cm3

python pothole.py --write-synth data/synth.ply    # data sintetis (GT diketahui)

python pothole.py --ply data/synth.ply --gt-volume 190.6 --gt-length 100 --gt-width 100 --gt-depth 40

# sensitivitas OFAT (CSV siap plot)
python pothole.py --ply data/lubang01/cloud.ply --gt-volume 512.3 --sweep voxel:0.002,0.005,0.01
python pothole.py --ply L.ply --gt-volume 512.3 --sweep cell:0.002,0.005,0.01 --csv data/sweep_cell.csv
python pothole.py --ply L.ply --gt-volume 512.3 --sweep ransac_thresh:0.002,0.005,0.01
```
Akuisisi: `python capture.py --out data/lubang01 --frames 30 --distance 1.0`

## Keputusan implementasi (alasan metodologis)
- **Segmentasi di raster kedalaman, bukan titik mentah.** Titik jarang membuat ROI pecah saat `cell` < jarak antar titik. Sel kosong diisi nilai sel terdekat (`distance_transform_edt`), lalu ROI = komponen terhubung `field > t_hole`.
- **Volume = Σ(kedalaman sel × luas sel)** pada ROI, termasuk sel kosong terisi. Kalau sel kosong dikeluarkan (rule `exclude`), volume ter-underestimasi sampai 60% saat coverage rendah.
- **RANSAC 2 pass.** Pass 2 hanya memakai inlier jalan utuh (`d ≥ −t_hole`) di annulus ≤3× diameter lubang, supaya bidang tidak tertarik ke dasar lubang.
- **Orientasi normal dipaksa otomatis** (`_orient_cavity`): ekor distribusi jarak dianggap cekungan (negatif). Tanpa ini, hasil tergantung tanda normal dari SVD → volume bisa 0.
- **Kedalaman maksimum diambil dari field sel**, bukan titik tunggal, agar tidak terpengaruh spike noise.
- **Diagnostik wajib lapor**: `plane_rms`, `contamin` (fraksi inlier bidang di footprint lubang, target <5%), `coverage`.

## Hasil awal pada data sintetis (bukan hasil penelitian)
`python fill_test.py` → 36 run (voxel 2/5/10 × cell 1/2/5/10 × data penuh/½ hilang/tengah hilang):

| aturan | maks \|error\| | median \|error\| |
|---|---|---|
| R1 exclude (hanya sel berdata) | 97,9% | 50,2% |
| R2 nearest fill (default) | 3,1% | 0,8% |

Bias R2 per sel membesar dengan ukuran sel: 0,3 mm (cell 1 mm) → 4,2 mm (cell 10 mm). Bias negatif konsisten saat data hilang di tengah (−1,1%…−3,1%): kedalaman terdalam tidak pernah bisa diisi.
| uji | hasil |
|---|---|
| volume vs analitik (190,6 cm3) | 189,2 cm3, −0,7% |
| kedalaman maks (GT 40 mm) | 41,0 mm |
| diameter OBB (GT 100 mm) | 98,4 mm |
| mirror sumbu z | volume identik (uji invariansi orientasi) |
| voxel 2→20 mm | volume berubah −1,0% … −2,6% (stabil) |
| cell 1→10 mm | volume berubah <1,6%, tapi L turun 100,6→91,9 mm dan coverage 11%→100% |

Implikasi sementara: **volume tahan terhadap perubahan parameter pada data bersih; dimensi dan coverage tidak.** Threshold RANSAC tidak berpengaruh pada bidang sintetis yang benar-benar rata → wajib diuji di data lapangan.

## Belum
- `capture.py` belum pernah dijalankan pada perangkat. OAK-D Lite = stereo pasif (tanpa IR), konfigurasi dibekukan di `config/acquisition-2026-12-03.json` (0,7–1,0 m) dan `config/acquisition-2026-12-03-05m-extended.json` (0,5 m, extended disparity); verifikasi API DepthAI v3 saat kamera tersambung.
- E2 (σ_eff per jarak, skala, coverage di aspal) — prioritas tertinggi.
- GT pasir/air dan validasi cetakan; protokol survei; baseline lapangan `B_field`.
