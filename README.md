# skripsi-pothole

> Arah skripsi aktif: segmentasi biner 3D lubang jalan per titik dan ablasi fitur. Bagian README di bawah mendokumentasikan pipeline volume/dimensi lama; lihat `research-context/CURRENT-STATE.md` untuk statusnya.

## Navigasi naskah dan agent

| Tujuan | Mulai dari |
| --- | --- |
| Revisi Bab I–III per subbab | [Daftar Isi modular](thesis/manuscript/DAFTAR_ISI.md) |
| Asal salinan naskah | [SOURCE.md](thesis/manuscript/SOURCE.md) |
| Pedoman ITK skema skripsi | [guide/README.md](guide/README.md) |
| Katalog pustaka | [reference/README.md](reference/README.md) |
| Aturan Codex/OpenCode dalam repo | [AGENTS.md](AGENTS.md) dan [.agents/AGENTS.md](.agents/AGENTS.md) |
| Verifikasi naskah | `python .agents/skills/manuscript-drafting-ops/scripts/verify_manuscript.py` |
| Verifikasi arsip pustaka | `python reference/verify_references.py` |
| Verifikasi paket bukti | `python thesis/evidence/verify_evidence.py` |


Pipeline estimasi dimensi & volume lubang jalan dari point cloud OAK-D Lite.
Angka acuan: **evaluasi akurasi** (dimensi + volume) dan **sensitivitas parameter** (OFAT).

## Struktur

| Folder | Isi |
|---|---|
| root | inti yang dipakai naskah: `pothole.py`, `capture.py`, `app.py`, `e2_*.py`, `e3_cell_thole.py`, `scale_calib.py`, `viz_pipeline.py`, `figures.py`, `check_angka.py`, `provenance.py` |
| `arsip/` | eksperimen awal B0/E1 dan uji bias (lihat `arsip/README.md`) |
| `alat/` | utilitas kamera: `preview.py`, `viewer_feed.py` |
| `data/` | data uji sintetis, CSV hasil, dan folder capture per sesi |
| `config/` | konfigurasi akuisisi beku |
| `predictions/` | pra-registrasi tertulis sebelum eksperimen dijalankan |
| `figures/` | gambar hasil `figures.py` |

## Isi
| File | Fungsi |
|---|---|
| `pothole.py` | pipeline: depth→cloud→SOR→voxel→RANSAC (2 pass)→ROI→OBB 2D→grid integration→metrik; + selftest + sweep OFAT |
| `capture.py` | akuisisi OAK-D Lite: N frame, median depth, K, std map, .ply, gerbang mutu `quality_gate()` |
| `app.py` | antarmuka *offline* (PySide6): preview RGB/depth/3D, rekam, indikator siap |
| `e2_sigma.py` | sigma_eff per ukuran sel dari `depth_frames.npy` |
| `e2_check.py` | gerbang lintas-sesi: sigma wajib naik monoton, sigma_d 0,25–1,5 px |
| `e2_mark_status.py` | tandai status tiap folder run E2 di `meta.json` |
| `e3_cell_thole.py` | E3a: sensitivitas sel × `t_hole` pada lubang sintetis |
| `scale_calib.py` | kalibrasi skala E2: jarak 3D dua titik vs panjang fisik |
| `viz_pipeline.py` | visualisasi per tahap pipeline untuk satu folder capture |
| `figures.py` | gambar E3 dari CSV → `figures/*.png` + `captions.json` |
| `check_angka.py` | cek angka draf naskah terhadap `data/klaim-angka.json` |
| `provenance.py` | commit, hash skrip, status working tree |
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
`python -m arsip.fill_test` → 36 run (voxel 2/5/10 × cell 1/2/5/10 × data penuh/½ hilang/tengah hilang):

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
- `capture.py` **sudah jalan pada perangkat** (14 Des 2026, 6 sesi E2: 3 sah, 3 ditandai `invalid`). Konfigurasi dibekukan di `config/acquisition-2026-12-03.json` (0,7–1,0 m) dan `config/acquisition-2026-12-03-05m-extended.json` (0,5 m, extended disparity).
- E2 final: sesi 0,5 m wajib memakai config *extended*, dan semua sesi harus tripod dengan jarak diukur sepanjang sumbu optik.
- Uji asap `pothole.py` pada data nyata (folder E2 sah) — belum pernah dijalankan.
- `app.py` diuji pada data tersimpan sebelum E4 (janji 3.3.3).
- E2 (σ_eff per jarak, skala, coverage di aspal) — prioritas tertinggi.
- GT pasir/air dan validasi cetakan; protokol survei; baseline lapangan `B_field`.
