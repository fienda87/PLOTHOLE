# METODOLOGI-AKTUAL

> Diperbarui: 2026-12-25. Basis: source code `C:\Users\acerr\Documents\skripsi-pothole` commit `e21799c` + modifikasi lokal (worktree kotor: `features.py`, `segment.py`, `annotate.py`; untracked `config/validity-2026-12-24-pilot.json`, `data/_batch_annotasi.json`, `experiments/`). Naskah acuan: v121 (24 Des 2026).
> Kolom pembanding: **Proposal** = definisi v121; **Kode** = implementasi aktual; **Eksperimen terakhir** = nilai yang benar-benar dipakai run terakhir.

## 1. Struktur repository

```
skripsi-pothole/
  capture.py         akuisisi OAK-D Lite + quality_gate
  features.py        fitur h, theta, kappa, roughness per piksel; selftest sintetis
  segment.py         regresi logistik, baseline, LOFO, metrik; depth_summary/depth_compare lokal
  pothole.py         pipeline volume/dimensi era lama (SOR, voxel, RANSAC 2-pass, grid, OBB)
  annotate.py        editor poligon RGB-only -> labels_gt.json/.npy
  uji_eksternal.py   uji asap dataset Fan (2019), belum ada hasil
  e2_sigma.py, e2_check.py, e2_mark_status.py, e3_cell_thole.py, scale_calib.py
  app.py             antarmuka PySide6 offline (preview, rekam)
  viz_pipeline.py, figures.py, check_angka.py, provenance.py
  config/            acquisition-2026-12-03.json, -05m-extended.json, validity-2026-12-24-pilot.json
  data/              sesi capture, CSV/JSON hasil, pilot data/Lxx_ITK
  experiments/a1_random_forest/   config + cache fitur + log (tanpa hasil model)
  arsip/             eksperimen lama era volume (B0/B1/E1/fill_test/noise) — tidak dipakai Bab III aktif
  predictions/       pra-registrasi tertulis (2026-11-28, 2026-12-09)
  figures/, alat/, research-context/
```

Catatan era: `pothole.py` dan `arsip/` adalah warisan arah lama (volume/dimensi/OBB) yang dipakai sebagai dasar baseline `h > t_hole`; arah skripsi sekarang adalah segmentasi biner per titik. README masih menggambarkan arah volume ("Pipeline estimasi dimensi & volume") — **konflik dokumentasi vs arah naskah v121**.

## 2. Ringkasan per komponen

| Komponen | Proposal (v121) | Kode (aktual) | Konfigurasi eksperimen terakhir | Ketidaksesuaian |
|---|---|---|---|---|
| Akuisisi | OAK-D Lite tripod nadir, 15 fps, konfigurasi beku | `capture.py`: DepthAI Camera+Left+Right+StereoDepth, align RGB, median N frame di host | Config 3 Des; 27–30 frame; 0,7 m; validity pilot 24 Des | Kunci filter di config deklaratif (tidak dipanggil di pipeline); preset depth tidak diset; `tilt_deg` tidak masuk meta |
| Jarak & sudut | ≤0,7 m; vertikal <5° (waterpass); relatif >8° peringatan | `quality_gate`: tilt_deg dari regresi bidang ROI; tolak drift saja; `tilt_warn` >8° | Semua pilot 0,7 m | Kode tidak memeriksa waterpass 5°; tilt kode = sudut bidang (bercampur kemiringan jalan) |
| Validitas | (baru di v121) piksel valid, margin, pita adaptif | `features.compute_features`: margin l/r 250/200, pita z [zmed−0,20; zmed+0,15] m | `validity-2026-12-24-pilot.json` status pilot-sementara | Margin/pita belum ada di naskah (hanya "valid" + fitur terhitung) |
| Point cloud | Proyeksi pinhole Pers. (2.3) fx=fy | `compute_features`: X=(u−cx)z/fx, Y=(v−cy)z/fy, Z=z; valid z 0,05–3,0 m | fx=fy=981,8876, cx=630,9347, cy=370,7950 | — |
| SOR + voxel | Sebelum bidang referensi (cabang bidang) | `P.preprocess`: SOR k=20, std=2,0; voxel 5 mm centroid; hanya pada cabang bidang (`_features_from_grid` jika `plane is None`) | voxel 0,005 m, sor_k 20, sor_std 2,0 | Di HEAD sebelum modifikasi lokal SOR/voxel tidak dipanggil di `compute_features`; **sudah diperbaiki lokal 24 Des** |
| RANSAC bidang | 2 tahap, orientasi menghadap kamera | `fit_reference_plane`: RANSAC 2000 iter seed 0 (default_rng(0)), thresh 5 mm, refit SVD; pass 2 inlier `d≥−t_hole` dalam ring ≤3× diameter; `_orient_cavity` via view_origin | thresh 0,005; t_hole 0,005; ring_max_factor 3,0; view_origin (0,0,0) | **RANSAC periferal belum ada di kode** (hanya kandidat); seed 0 tidak dicatat di meta |
| Kedalaman relatif | h = −(n·p+d₀), positif = cekungan | `dist=grid@n_ref+d0; h=−dist` | — | Sama |
| Sudut normal | θ = sudut(n lokal, n bidang), regresi lokal | `local_pca`: normal dari regresi Z~aX+bY+c (bukan eigenvector λ kecil); cos=|n·n_ref| → 0–90° | win 31 px, min_pts 200 | Sama; normal via regresi |
| Kelengkungan | κ=λ₀/Σλ, (2.8) | `kappa=clip(lo/max(tr,1e-15),0,1)`; eigh ascending | — | κ=0 saat Σλ=0 (bukan tak terdefinisi); sesuai v121 2.7.3 |
| Kekasaran | R = RMS residu bidang lokal | `resid_rms=sqrt(clip(var_res,0,∞))` dengan var_res = vzz−a·vxz−b·vyz | — | Docstring lama masih menyebut R=√λ0 — konflik dokumentasi |
| Fitur tak valid | jendela <200 titik/regresi singular ditandai tidak valid | `ok = n>=min_pts`; `weak=det<1e-18` → a=b=0; normal NaN bila !ok | — | — |
| Standardisasi | Statistik data latih per lipatan | `_design`: mean/std (bukan median); scale<1e-9→1,0; nonfinite→0; `lofo_eval`: mean/std gabungan data latih tiap fold | — | Docstring modul menyebut median — konflik dokumentasi kecil |
| Regresi logistik | Sigmoid, L2 α=0,01, intersep tanpa penalti, ambang 0,5 | `fit_logistic`: IRLS/Newton 40 iter, reg=l2·[0,1,…,1], l2=0,01, step tol 1e-8; `predict_variant`: p≥0,5 | α=0,01, ambang 0,5, max_n 30000/fold (lofo) atau 60000 (fit_variant) | Subsampling acak max_n bisa mengubah komposisi kelas (tidak diatur) |
| Random Forest (A1) | Tidak ada di Bab I–III (di luar batas f) | `experiments/a1_random_forest/`: config + cache fitur + log; **tidak ada hasil/IoU** | — | PILOT: eksperimen dihentikan sementara 24 Des |
| Baseline geometris | h>t_hole, komponen 8-arah terbesar, tie-break argmax | `baseline_mask`: `deep=isfinite(h)&(h>t_hole)`; `ndimage.label(structure=ones(3,3))`; `argmax(sizes)`; `binary_fill_holes` | t_hole=0,005 m (tetap; belum dipilih di lipatan dalam) | t_hole belum dituning di lipatan dalam |
| Post-processing | (tidak ada di naskah) | Tidak ada morfologi pada prediksi model/baseline selain fill_holes baseline | — | — |
| Ground truth | Poligon RGB diproyeksikan ke titik, 1 poligon/lubang | `annotate.py` RGB-only: fillPoly → `labels_gt.npy` uint8 (1=lubang) pada grid 720×1280 | 11 sesi pilot, 1 poligon masing-masing | Proyeksi 3D eksplisit tidak ada di kode; galat registrasi belum diukur |
| Nested LOFO | Nested LOOH; pemilihan parameter lipatan dalam; test luar | `lofo_eval`: LOFO 1 tingkat per grup (folder); 1 fold = 1 sesi; tidak ada nested; tidak ada sesi→lubang mapping | — | **Belum nested**, belum pemetaan lubang fisik |
| Varian ablasi | A,B,C,D + 4 leave-one-out dari D (7 konfigurasi unik) | `VARIANTS` hanya A,B,C,D | — | **Varian leave-one-out belum ada di kode** |
| Metrik | IoU mikro, IoU makro, F1, presisi, recall, AP, bootstrap, Spearman | `score_mask`: tp/fp/fn → IoU, precision, recall, F1 (NaN bila penyebut 0); `_macro`: rata-rata fold | — | Belum ada AP, bootstrap, Spearman, IoU mikro eksplisit |
| Kedalaman maksimum | H = max h pada mask; P95; Δ_mask = H_pred − H_acuan | `depth_summary`: H_mm=max(h[m]*1000) (termasuk nonpositif), P95_mm=persentil 95, positive=H>0; `depth_compare`: Δ=Hpred−Hacuan; **belum dipanggil CLI/lofo** | — | Fungsional ada, belum terintegrasi ke evaluasi |
| Missing depth | piksel invalid = data hilang, indeks disimpan; tidak imputasi | Tidak ada depth → NaN → valid False; tidak diimputasi; evaluasi `eval_mask_for` = valid ∧ finite semua fitur | — | — |
| Prediksi kosong | IoU/F1 = 0; presisi tidak terdefinisi | `score_mask`: IoU NaN bila tp+fp+fn=0; presisi NaN bila tp+fp=0; F1=0 bila P+R≤0 | — | Pembedaan NaN vs 0 sudah ada |
| Data leakage | Pisah per lubang; statistik latih; tanpa fitur uji | `lofo_eval`: standardisasi dari fold latih (gabungan n−1), diterapkan ke uji; `compute_features` tanpa label; `lofo_eval` tidak memakai data uji untuk fitting | — | 1 lipatan = 1 sesi (belum per lubang fisik) |
| Registrasi RGB–depth | Peta RGB dipadankan ke depth, galat median ≤2 px, P95 ≤4 px | `capture.py` align via DepthAI (`inputAlignTo`/`setDepthAlign`); tidak ada skrip pengukuran galat | — | **Pengukuran galat registrasi belum ada** |
| Antarmuka | mode pratinjau kendali mutu, evaluasi pakai frame tersimpan | `app.py` preview RGB/depth/3D, rekam | — | — |

## 3. Detail kode per modul

### 3.1 `capture.py`
- Socket: RGB=CAM_A, LEFT=CAM_B, RIGHT=CAM_C.
- `build_pipeline(cfg)`: Camera RGB request 1280×720@15; kamera kiri/kanan 640×480@15 → StereoDepth; `rgb_out.link(stereo.inputAlignTo)`; `stereo.setSubpixel(True)`, `setLeftRightCheck(True)`, `setExtendedDisparity(cfg, default False)`, `setDepthAlign(RGB)`. Tidak ada `setMedianFilter` atau filter lain.
- K dan depth: `p.getDefaultDevice().readCalibration().getCameraIntrinsics(RGB, 1280, 720, keepAspectRatio=True)`; depth mm, 0→NaN; `med = nanmedian`, `std = nanstd`.
- `quality_gate(stack_mm, K)`: `DRIFT_SIGMA_FACTOR=3.0`, `DRIFT_FLOOR_MM=5.0`, `TILT_WARN_DEG=8.0`; ROI pusat s=min(120,h//4,w//4); drift = median blok akhir − awal; sigma = nanmedian(nanstd pusat); tilt dari regresi `med = a·x+b·y+c` pada ROI 800×520 px (valid 200–2500 mm); `drift_limit_mm=max(3σ,5)`; gagal drift → `SystemExit` (kecuali `--force`); `tilt_warn = tilt>8`.
- Output: `depth_frames.npy` uint16 (N,H,W mm), `depth_median.npy` float32 meter, `depth_std.npy` mm, `K.npy`, `rgb.png`, `config.json`, `meta.json`, `cloud.ply`.

### 3.2 `features.py`
- `DEFAULTS`: `win=31`, `min_pts=200`, `ransac_thresh=0.005`, `t_hole=0.005`, `ring_max_factor=3.0`, `voxel=0.005`, `sor_k=20`, `sor_std=2.0`, plus `margin_l=250, margin_r=200, margin_t=0, margin_b=0, band_near=0.20, band_far=0.15, zmed_box=[250,1079,120,600]` dari `config/validity-2026-12-24-pilot.json` (env `POTHOLE_VALIDITY_CONFIG`).
- `compute_features(depth_m, K, view_origin=(0,0,0), **kw)`: valid awal `isfinite & 0.05<z<3.0`; buang margin; hitung `zmed` pada kotak (jika kotak berisi) lalu batasi `zmed−band_near ≤ z ≤ zmed+band_far`; grid kamera X=(u−cx)z/fx, Y=(v−cy)z/fy, Z=z.
- `_features_from_grid(grid, valid, plane=None, view_origin=(0,0,0), **kw)`: jika `plane is None` → `P.preprocess(grid[valid], voxel, sor_k, sor_std)` → `P.fit_reference_plane(cloud, ransac_thresh, t_hole, ring_max_factor, view_origin)`; gagal → `RuntimeError("plane fit gagal")`. `n_ref,d0=plane`; `h = −(grid·n_ref+d0)`; `local_pca(grid, valid, win=31, min_pts=200)`; `theta = degrees(arccos(clip(|nrm·n_ref|,0,1)))` bila ok; `kappa`, `roughness` (resid_rms), `n_local`, `normal`. `info`: plane_normal, plane_d, plane_rms, inlier_ratio, n_valid.
- `local_pca`: akumulasi uniform_filter jendela win×win; kovarians 3×3; `eigh`; normal = (−a,−b,1)/norm dari regresi Z~aX+bY+c; `weak = |vxx·vyy−vxy²| < 1e-18` → a=b=0; `kappa = clip(lo/max(lo+mid+hi, 1e-15), 0, 1)`; `resid_rms = sqrt(clip(vzz−a·vxz−b·vyz, 0, ∞))`; `ok = n >= min_pts`; NaN bila `!ok`.
- `_render_grid(a=0.05, h_depth=0.04, z0=0.7, K=fx 981.8876 cx 630.9347 cy 370.7950, shape=(720,1280), noise=0.00271, seed=0, hole=True)`: dipakai selftest/E3 sintetis; derau ditambahkan pada z lalu x,y direkonstruksi dari z berderau (setara derau z sebelum proyeksi 3D).
- `selftest()`: 10 cek bidang datar vs lubang sintetis.

### 3.3 `segment.py`
- `VARIANTS = {"A": ("h",), "B": ("h","theta"), "C": ("h","theta","kappa"), "D": ("h","theta","kappa","roughness")}`.
- `baseline_mask(feats, t_hole=0.005)`: `deep = isfinite(h) & (h > t_hole)`, `label(..., structure=ones((3,3)))` (8-arah), komponen terbesar `argmax(sizes)+1`, `binary_fill_holes`, tanpa morfologi lain.
- `load_session(folder, labels=None)`: muat `depth_median.npy` (meter), `K.npy`; `F.compute_features(med,K)`; GT `labels_gt.npy` (>0); tanpa crop (crop `crop_working_range` dihapus di versi lokal).
- `_design(feats, names, valid, med=None, scale=None)`: `med = nanmean(X[valid])`, `scale = nanstd(X[valid])`; `scale<1e-9 → 1.0`; `Z=(X−med)/scale`; nonfinite → 0.
- `fit_logistic(X, y, l2=1e-2, iters=40)`: IRLS/Newton, desain [1,X], `reg = l2*[0,1,…,1]` (intersep tanpa penalti), `D=[1,X]`, `z=clip(Dw,−30,30)`, `p=sigmoid`, `W=max(p(1−p),1e-6)`, gradien `Dᵀ(p−y)+reg·w`, Hessian `(D·W)ᵀD+diag(reg+1e-9)`, step solve, stop `‖step‖<1e-8`; tanpa bobot kelas.
- `proba(w,Z)`; `fit_variant(feats, gt, valid, names, max_n=60000, seed=0)` subsample acak; `predict_variant(feats, valid, model, thresh=0.5)`: `pred = valid & (p>=0.5)`.
- `score_mask(pred, gt, mask)`: IoU, precision, recall, F1 (NaN/0 rules); tidak ada AP.
- `lofo_eval(groups, max_n=30000, seed=0, thresh=0.5)`: 1 grup = 1 sesi; baseline skor sekali; untuk tiap varian: fold i, latih = n−1 grup (tiap grup subsample max_n=30000, seed+i), gabung, mean/std dari gabungan latih, `fit_logistic`; uji fold i dengan stat latih. Return row `{variant, macro:{iou,precision,recall,f1}, folds}`.
- `run_session`/`run_lofo`/`selftest` (3 grup sintetis 24×24).
- `depth_summary`: `m=mask & eval_mask & isfinite(h)`; `H_mm=max` (tanpa membuang negatif); `P95_mm`; `positive = H_mm>0`; kosong → `n=0, None, False`.
- `depth_compare`: Hpred, Hacuan, `delta_mm = Hpred − Hacuan`. Belum dipanggil CLI.

### 3.4 `pothole.py` (era volume; dipakai untuk preprocessing/RANSAC bidang)
- Default: `voxel=0.005 m`, `sor_k=20`, `sor_std=2.0`, `ransac_thresh=0.005 m`, `ransac_n=3` (tidak dipakai), `ransac_iters=2000`, `t_hole=0.005 m`, `cell=0.002 m`, `ring_max_factor=3.0`.
- `pointcloud_from_depth`: valid 0,1<z<3,0 m; X=(u−cx)z/fx, Y=(v−cy)z/fy.
- `crop_working_range(lo=0.90, hi=1.10, trim=0.03)`: era lama; sudah tidak dipakai `segment.load_session` lokal.
- `preprocess(pts, voxel, sor_k, sor_std)`: SOR kNN (k=min(sor_k,len)) mean-distance ≤ mean+2·std; keep>100; voxel = floor(pts/voxel) int64, centroid rata-rata per sel; SOR dulu lalu voxel.
- `fit_plane_ransac(pts, thresh, n_iter=2000, rng=None)`: RNG `default_rng(0)` bila None; sampel 3 titik tanpa penggantian; inlier `|dist|<thresh` strict; refit SVD; rms inlier; inlier_ratio.
- `fit_reference_plane(pts, thresh, t_hole, ring_factor, rng=None, view_origin=None)`: pass 1 RANSAC → `_orient_cavity` (bila view_origin: normal menghadap origin; fallback ekor `|dist|>3·thresh`) → `d=n·p+d0`, `hole = d < −t_hole`; pusat/basis bidang; `diam = max(ptp(uv hole))`; ring `r ≤ max(ring_factor·diam, 2·thresh)`; pass 2 `sel = inl & ~hole & ring`, minimal 50 titik → refit SVD → orientasi → hitung ulang `d`, `hole`; `contamin` = fraksi inlier di dalam convex hull hole.
- `_refit`: centroid + `vh[-1]`; `_basis`: e1,e2 ortonormal.
- `raster_depth`: `d=−plane_dist` (positif = di bawah bidang), cell 2 mm, rata-rata per sel, sel kosong diisi nearest (`distance_transform_edt`, R2).
- `hole_roi(field, t_hole)`: `field>t_hole` (strict), 8-arah, terbesar, `binary_fill_holes`; `obb_2d`: convex hull + rotating calipers; `measure`: ROI <5 sel → `RuntimeError`; volume=Σ(clip(field,0,∞))·cell² pada ROI; `max_depth = field[roi].max()`; `coverage = occ[roi].mean()`; `contamin`, `plane_rms`.
- `selftest`: volume analitik `a=50 mm, h=40 mm` = 190,6 cm³; `synth_pothole` 12.000 titik tutup bola + 60.000 jalan, noise 1 mm (mode xyz/z2), `cam_origin=(0,0,0.7)`; `sweep` OFAT.

### 3.5 `annotate.py`
- RGB-only; `PolyEditor(folder, med, rgb)`; `save()` → `labels_gt.json` (protocol `protokol-anotasi-v1`, annotator "Risky Alfienda", date, polygons_px); `project_labels(folder)` → `labels_gt.npy` uint8 (fillPoly → 1/0); `batch_annotate(pattern)` → `data/_batch_annotasi.json`.

### 3.6 Skrip eksperimen
- `uji_eksternal.py`: dataset Fan 2019 — `ptcloud*.mat` xyzPoints mm→m, label kanal merah >0, crop bbox GT +150 px, valid 0,05<z<3,0, subsample 40000 seed 0, `fit_reference_plane(0.005, 0.005, 3.0)`, `F._features_from_grid(g,v,plane=plane)`; `em = v & finite(theta,kappa,roughness)`; baseline + A–D in-sample + LOFO lintas frame; **output stdout saja; tidak ada hasil tersimpan**.
- `e2_sigma.py`: sigma_eff per blok p×p, p∈{1,2,4,8,16,32}, cell_mm = p·z/f·1000.
- `e2_check.py`: FX=981,8876342773438; baseline 75,0 mm; sigma_d ∈ [0,25; 1,5] px; sigma harus naik monoton ketat antarjarak.
- `e3_cell_thole.py`: sel 2/5/10/20 mm × t_hole 2/3/5/8/10/15 mm pada sintetis, CAM=(0,0,1.5); CSV `data/e3_cell_thole.csv`.
- `scale_calib.py`: kalibrasi skala 2 titik (L_fisik/L_ukur), galat panjang %, implikasi volume `s³−1`.
- `e2_mark_status.py`: tandai status folder E2 di meta.json.

## 4. Alur akuisisi RGB dan stereo depth (ringkas)

RGB CAM_A → requestOutput 1280×720@15; LEFT/RIGHT CAM_B/CAM_C → 640×480@15 → StereoDepth (subpixel, LR-check, extended false, depth align RGB, alignTo RGB) → frame depth uint16 mm (aligned) + 1 RGB → stack N frame → host median (NaN untuk 0) → depth_median meter + depth_std mm → quality_gate → simpan.

## 5. Parameter numerik aktual (ringkas dengan satuan)

| Parameter | Nilai | Sumber |
|---|---|---|
| Resolusi stereo / RGB / depth | 640×480 / 1280×720 / 1280×720 px | config, meta |
| fps / settle | 15,0 fps / 2,0 s | config |
| Baseline stereo | 75 mm | spesifikasi |
| Intrinsik | f=981,8876 px; cx=630,9347; cy=370,7950 | K.npy pilot |
| Jumlah frame pilot/datar | 27–30 | meta |
| Jarak kerja pilot | 0,7 m (label) ≈ median depth 0,63–0,77 m | meta |
| Drift gate | `max(3σ, 5 mm)` | capture.py |
| Tilt warn | 8° | capture.py |
| Valid depth awal | 0,05–3,0 m | features.py |
| Margin validitas pilot | kiri 250 px, kanan 200 px, atas 0, bawah 0 | validity config |
| Pita adaptif | zmed −0,20 m s.d. +0,15 m; kotak zmed x 250–1079, y 120–600 px | validity config |
| Jendela fitur | 31×31 px (≈22 mm @0,7 m, f 982) | features.py |
| Min titik valid jendela | 200 | features.py |
| SOR | k=20, std=2,0 | features.py/pothole.py |
| Voxel | 5 mm (centroid) | features.py/pothole.py |
| RANSAC | inlier 5 mm, 2000 iter, seed 0 | pothole.py |
| Ring pass 2 | ≤3× diameter lubang, minimal 10 mm | pothole.py |
| t_hole baseline | 5 mm (tetap) | segment.py |
| L2 α / ambang prob | 0,01 / 0,5 | segment.py |
| IRLS | 40 iter, tol 1e-8; step clip z ±30 | segment.py |
| Subsample latih | 30.000 per grup per fold (lofo_eval); 60.000 (fit_variant) | segment.py |
| Sel raster legacy | 2 mm | pothole.py |
| Pita tepi | 2 px utama + 4 px sensitivitas | naskah 3.3.10 |
| Level derau E3 (rencana) | {0,1,2,3,5,7} mm, ≥5 seed, 0,70 m | naskah 3.3.11 |

## 6. Ketidaksesuaian yang masih ada (ringkas)

1. `segment.lofo_eval`: LOFO 1 tingkat per folder; belum nested, belum mapping sesi→lubang fisik, belum pemilihan parameter di lipatan dalam.
2. Varian leave-one-out (D tanpa h/θ/κ/R) belum diimplementasi; hanya A–D.
3. AP, IoU mikro eksplisit, bootstrap, Spearman belum ada di kode.
4. Analisis kesalahan tepi/nontepi (pita 2/4 px) belum ada kode.
5. E3 derau sintetis (pipeline derau pada data nyata) belum ada skrip (e3_cell_thole = warisan volume).
6. LODO dua arah / kelompok 6 lubang di `uji_eksternal.py` belum.
7. Pengukuran galat registrasi RGB–depth belum ada skrip; `annotate.project_labels` langsung mask 2D tanpa proyeksi 3D.
8. `depth_summary`/`depth_compare` ada tetapi belum terhubung ke evaluasi/CLI.
9. t_hole baseline tetap 5 mm (naskah: dipilih di lipatan dalam).
10. RANSAC periferal belum di kode; crop_working_range sudah dihapus dari segment lokal.
11. Docstring `features.py` masih v5.2 & R=√λ0; docstring `_design` menyebut median padahal kode mean; README masih arah volume.
12. Nilai parameter awal (31 px, 200, 5 mm, 5 mm, 5 mm) belum hasil pemilihan lipatan dalam.
13. Seed RANSAC 0 tidak dicatat di meta; `tilt_deg` tidak tercatat di meta.
14. Eksperimen A1 Random Forest: baru cache fitur, belum ada hasil.
