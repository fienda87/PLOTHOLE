# DATASET-ACQUISITION

> Diperbarui: 2026-12-25. Kode acuan: commit `e21799c` + modifikasi lokal 24 Des. Sumber: `capture.py`, `config/*.json`, `data/pilot data/*`, `data/datar_*`, `annotate.py`, `data/_batch_annotasi.json`, meta.json/catatan.md/labels_gt.json per sesi, vault Putaran 48.

## 1. Spesifikasi kamera OAK-D Lite

- Stereo pasif, 2 sensor monokrom OV7251 global shutter (tanpa pemancar IR / dot projector), baseline antarlensa 75 mm.
- Stereo internal 640×480 px; keluaran kedalaman 1280×720 px, disejajarkan (align) ke kamera RGB (socket CAM_A).
- Intrinsik dari kalibrasi perangkat (`readCalibration`, `keepAspectRatio=True`), tersimpan `K.npy`: fx=fy=981,8876 px; cx=630,9347; cy=370,7950 (semua sesi pilot identik).
- Pabrikan: galat jarak <2% untuk <3 m @480p (akses 3 Des 2026); bukan akurasi penelitian.
- FOV ~86° D / 73° H / 58° V.

## 2. Konfigurasi akuisisi (dibekukan 2026-12-03, `config/acquisition-2026-12-03.json`)

- fps 15,0; settle 2,0 s; stereo 640×480; RGB 1280×720; subpixel ON; LR-check ON; extended disparity OFF; seluruh filter on-device (median/spatial/temporal/speckle) OFF deklaratif — **catatan: `build_pipeline()` tidak membaca kunci filter; median N frame dilakukan di host**.
- Konfigurasi terpisah 0,5 m `acquisition-2026-12-03-05m-extended.json`: extended disparity ON (dipakai sesi 0,5 m saja; jangan dicampur dengan 0,7–1,0 m).
- Open question di config (belum diputuskan): preset depth (DEFAULT/HIGH_DENSITY/HIGH_ACCURACY), jumlah frame N (1 vs 15/30).
- Jumlah frame aktual per sesi: 30 (kebanyakan sesi datar), 27–30 (pilot; lihat tabel).
- Konfigurasi validitas pilot sementara `config/validity-2026-12-24-pilot.json` (status `pilot-sementara`, belum final): margin kiri 250 px, kanan 200 px, atas/bawah 0; pita kedalaman adaptif kandidat E: band_near 0,20 m, band_far 0,15 m di sekitar median kotak `zmed_box=[250,1079,120,600]` (x∈[250,1079], y∈[120,600]). Efek: x valid ∈[250,1079], z valid ∈ [zmed−0,20; zmed+0,15] m.

## 3. Alur akuisisi (`capture.py`)

- Tripod statis, kamera menghadap nadir; jarak diukur sepanjang sumbu optik dengan meteran (nilai `--distance` dicatat manual di meta; jarak aktual = median depth).
- N frame depth uint16 (mm, invalid=0) dikumpulkan; RGB direkam sekali; K dari kalibrasi perangkat.
- Host: `depth_median.npy` = median antar-frame (float32, **meter**, NaN invalid); `depth_std.npy` = simpangan antar-frame (mm).
- Gerbang mutu `quality_gate()`: drift pusat ROI pusat (blok s=min(120,H/4,W/4)) = `|per_frame[-1]−per_frame[0]|`; tolak jika `|drift| > max(3σ, 5 mm)`; tilt dipakai dari regresi bidang ROI 800×520 px, `tilt > 8°` hanya peringatan (`tilt_warn`); `distance_axis_m` dari intersep.
- Metadata `meta.json` per sesi: device, frames, fps, distance_m (manual), note, config, socket, size, fx/fy/cx/cy, valid_ratio, depth_median_mm, std_median_mm, git_commit, timestamp, dan blok `qual` (drift_mm, sigma_mm, tilt_deg, distance_axis_m, drift_limit_mm, drift_ok, tilt_warn).
- `cloud.ply` ditulis (Open3D) dari titik valid >100.

## 4. Struktur folder dan format

- `data/<nama_sesi>/`: `depth_frames.npy` (N,720,1280 uint16 mm), `depth_median.npy` (720,1280 float32 meter), `depth_std.npy` (mm), `K.npy` (3×3), `rgb.png`, `config.json`, `meta.json`, `cloud.ply`; sesi berlabel tambah `labels_gt.json` + `labels_gt.npy`.
- `data/pilot data/Lxx_ITK/` + `catatan.md` (formulir lapangan).
- **Peringatan satuan**: `depth_median.npy` dalam METER meski meta menulis `depth_median_mm` (mm) — konsumen yang mengasumsikan mm akan salah skala 1000×.

## 5. Prosedur anotasi manual (`annotate.py`, versi lokal 24 Des)

- Protokol `protokol-anotasi-v1`; editor poligon **RGB-only** (buta depth): klik=titik, n=poligon baru, u=undo, ENTER=simpan, ESC=batal; zoom/pan.
- `labels_gt.json`: session, protocol, annotator "Risky Alfienda", date, `polygons_px` (piksel RGB), notes.
- `labels_gt.npy`: uint8 720×1280, 1=pothole, 0=bukan (fillPoly poligon). Catatan implementasi: proyeksi langsung mask 2D pada grid RGB yang sama ukuran dengan depth; **tidak** ada proyeksi 3D eksplisit; galat registrasi RGB–depth belum diukur.
- `catatan.md` per sesi pilot: ID lubang fisik (sementara = nomor sesi), lokasi (ITK), tanggal, perangkat, kondisi aspal (kering), tertutup objek (tidak), waterpass (tidak diukur), H_fisik 1/2/3/median (`_belum diisi_`).

## 6. Definisi kelas dan kriteria inklusi/ekskusi

- Kelas lubang: depresi aspal dengan tepi patah; retak tipis tanpa depresi, tambalan, noda = bukan lubang. Batas mengikuti tepian terakhir teramati pada RGB.
- Kriteria inklusi sampel lapangan: kedalaman awal > 20 mm (mistar/penggaris, penyaring sampel, bukan label per titik); aspal kering; tidak berair/terisi; permukaan jalan normal di sekeliling ≥ setengah piksel valid.
- Eksklusi sesi: gagal gerbang drift; kemiringan vertikal > 5° (waterpass); lubang berair; oklusi objek; registrasi gagal.

## 7. Tabel 11 sesi pilot (`data/pilot data/`, 24 Des 2026, semua jarak 0,7 m)

Proporsi GT = piksel GT terhadap frame; GT∩valid/valid = proporsi GT di antara piksel valid; bbox GT dalam (baris, kolom); depth GT median/mean/max pada GT∩valid dalam mm. "Masalah" = artefak tercatat.

| Sesi | Timestamp | Frame | Px GT | Prop. GT | GT∩valid/valid | GT valid frac | Bbox GT (baris,kolom) | Depth GT med/mean/max (mm) | Non-GT med (mm) | Valid frame | GT dalam margin config | Titik poligon | Masalah |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| L01 | 12:55:29 | 30 | 205.833 | 22,33% | 26,08% | 100% | 0–581, 417–990 | 708 / 707,8 / 719,5 | 693 | 85,63% | 100% | 77 | — |
| L02 | 12:56:36 | 30 | 164.943 | 17,90% | 21,11% | 100% | 111–521, 268–915 | 694 / 694,0 / 707,0 | 675,5 | 84,77% | 100% | 78 | — |
| L03 | 12:57:04 | 27 | 186.139 | 20,20% | 23,77% | 100% | 28–547, 316–855 | 696 / 696,9 / 710,0 | 691 | 84,96% | 100% | 75 | — |
| L04 | 12:58:04 | 27 | 202.384 | 21,96% | 25,77% | 100% | 9–557, 367–892 | 721 / 715,8 / 726,0 | 686 | 85,21% | 100% | 46 | — |
| L06 | 12:59:58 | 27 | 101.187 | 10,98% | 12,86% | 100% | 122–450, 360–861 | 759 / 760,2 / 776,0 | 740 | 85,40% | 100% | 51 | — |
| L14 | 13:00:32 | 27 | 374.867 | 40,68% | 46,49% | 97,61% | 3–605, 2–1070 | 758 / 880,0 / 54.402 | 745 | 85,39% | 74,63% | 95 | 3.881 px GT >5 m (1,06%); poligon sentuh tepi kiri-atas; P95 h rendah (7,3 mm) |
| L08 | 13:01:45 | 27 | 372.690 | 40,44% | 42,54% | 90,61% | 108–505, 0–1279 | 774 / 904,8 / 60.446 | 758 | 86,13% | 69,06% | 77 | 2.860 px GT >5 m (0,85%); poligon sentuh x=0 dan x=1279 |
| L09 | 13:02:37 | 27 | 617.983 | 67,06% | 73,95% | 95,07% | 24–719, 0–1276 | 767 / 866,5 / 58.855 | 736 | 86,21% | 78,60% | 62 | 4.386 px GT >5 m (0,75%); sentuh x=0 & y=719; P95 h 5,2 mm; median h −0,3 mm (outlier tepi) |
| L10 | 13:04:09 | 27 | 154.732 | 16,79% | 19,84% | 100% | 120–493, 320–974 | 642 / 639,3 / 652,0 | 626 | 84,63% | 100% | 43 | — |
| L12 | 13:04:29 | 27 | 183.630 | 19,93% | 23,38% | 100% | 99–531, 249–968 | 650 / 650,5 / 665,0 | 636 | 85,24% | 100% | 57 | — |
| L13 | 13:05:07 | 27 | 435.658 | 47,27% | 50,75% | 90,74% | 84–676, 0–1279 | 686 / 806,1 / 57.265 | 661 | 84,52% | 81,61% | 171 | 2.760 px GT >5 m (0,70%); sentuh x=0 & x=1279; poligon paling kompleks |

- Kolom H_fisik (1/2/3/median), kondisi detail, waterpass: **UNKNOWN / belum diisi** di semua `catatan.md`.
- Kualitas permukaan referensi per sesi: belum dihitung formal (kriteria bidang datar baru belum dijalankan). PILOT_FINDING dari audit 24 Des: bidang RANSAC pada L03/L09/L14 jatuh di dasar cekungan (bukan kesalahan anotasi); outlier depth terkonsentrasi di tepi frame (x≈73–80 dan x≈1132–1139); baseline RANSAC IoU 0,045–0,840; H_ref 22,7–105,2 mm (nilai audit, belum final).
- Nasib sesi lain: L05, L07 dihapus user (gambar blur); L11 tidak pernah ada; L15 pernah dikembalikan lalu dihapus. `datar_0p70m_125809` (12:58:41, di antara L04 dan L06) dibuang ke `_dibuang_2026-12-24/`: sudut bidang 8,8° dan RGB-nya berisi lubang, bukan aspal datar.
- Urutan akuisisi 24 Des: L01→L04, L06, L14, L08, L09, L10, L12, L13 (L14 sebelum L08).
- `std_median_mm` per sesi: L01 4,74; L02 1,75; L03 1,60; L04 8,01; L06 2,11; L08 1,83; L09 3,70; L10 1,63; L12 1,93; L13 2,06; L14 2,48.

## 8. Sesi bidang datar (`data/datar_*`, 22 folder + 1 dibuang)

| Folder | Timestamp | Jarak (m) | Frame | valid_ratio | depth_median (mm) | std_median (mm) | Status/catatan |
|---|---|---|---|---|---|---|---|
| datar_0p50m_143859 | 12-19 14:39 | 0,5 | 30 | 0,8120 | 534,0 | 2,40 | — |
| datar_0p50m_165908 | 12-14 16:59 | 0,5 | 30 | 0,8412 | 510,0 | 2,09 | pilot-e2; batch tanpa extended disparity (protokol 0,5 m dilanggar); σ 1 px 2,05 mm |
| datar_0p50m_171020 | 12-14 17:10 | 0,5 | 30 | 0,8605 | 540,5 | 50,51 | invalid: kamera bergerak, drift +161 mm, σ 46 mm |
| datar_0p70m_023304 | 12-18 02:35 | 0,7 | 30 | 0,8201 | 698,0 | 428,32 | std ekstrem tanpa status |
| datar_0p70m_023602 | 12-18 02:40 | 0,7 | 30 | 0,8637 | 711,5 | 6,26 | — |
| datar_0p70m_024009 | 12-18 02:47 | 0,7 | 30 | 0,8595 | 693,0 | 6,38 | — |
| datar_0p70m_024754 | 12-18 02:50 | 0,7 | 30 | 0,8463 | 767,0 | 4,57 | — |
| datar_0p70m_141057 | 12-19 14:17 | 0,7 | 30 | 0,8393 | 731,0 | 1,36 | — |
| datar_0p70m_141712 | 12-19 14:17 | 0,7 | 30 | 0,8388 | 728,0 | 1,35 | — |
| datar_0p70m_141731 | 12-19 14:20 | 0,7 | 30 | 0,8353 | 727,5 | 1,54 | — |
| datar_0p70m_142036 | 12-19 14:36 | 0,7 | 30 | 0,7908 | 686,0 | 1,35 | ada GT (159.397 px, 17,30% frame; 1.397 px >5 m) |
| datar_0p70m_143636 | 12-19 14:37 | 0,7 | 30 | 0,8505 | 721,5 | 27,49 | std tinggi tanpa status |
| datar_0p70m_143709 | 12-19 14:37 | 0,7 | 30 | 0,8587 | 756,5 | 11,14 | — |
| datar_0p70m_143732 | 12-19 14:37 | 0,7 | 30 | 0,8761 | 1135,0 | 41,25 | outlier z/std |
| datar_0p70m_143940 | 12-19 14:39 | 0,7 | 30 | 0,8314 | 735,5 | 7,48 | — |
| datar_0p70m_165557 | 12-14 16:58 | 0,7 | 30 | 0,8601 | 679,0 | 2,71 | pilot-e2 sah; σ 1 px 2,71 mm; drift −3 mm; ada features.npz |
| datar_0p70m_170856 | 12-14 17:10 | 0,7 | 30 | 0,8527 | 656,0 | 5,16 | invalid (drift +14 mm, σ 4,79 mm); ada GT (75.947 px, 8,24% frame) + features.npz |
| datar_0p90m_143750 | 12-19 14:37 | 0,9 | 30 | 0,8264 | 861,5 | 3,36 | — |
| datar_0p90m_143803 | 12-19 14:38 | 0,9 | 30 | 0,8400 | 835,5 | 2,74 | — |
| datar_0p90m_143832 | 12-19 14:38 | 0,9 | 30 | 0,8379 | 964,0 | 3,79 | — |
| datar_0p90m_165944 | 12-14 17:00 | 0,9 | 30 | 0,8796 | 860,5 | 6,49 | pilot-e2; σ 6,49 mm > t_hole 5 mm; drift +15 mm |
| datar_0p90m_171056 | 12-14 17:11 | 0,9 | 30 | 0,8692 | 944,0 | 3,47 | invalid (σ < 0,7 m tak fisik; z 942 vs label 900) |
| _dibuang/datar_0p70m_125809 | 12-24 12:58 | 0,7 | 27 | 0,8532 | 750,0 | 2,06 | dibuang: tilt 8,8°; RGB berisi lubang |

- Hanya 6 dari 23 sesi datar memiliki `status` di meta (3 pilot-e2, 3 invalid); 16 sisanya tanpa status — jangan dianggap sah tanpa pemeriksaan.
- E2 final 12 Des (folder 19xxxx, sudah dihapus): σ_median tidak monoton (5,10 / 11,28 / 10,31 mm @0,5/0,7/0,9 m) → digantikan batch 14–19 Des.

## 9. Rencana karakterisasi sensor / bidang datar berikutnya

- `datar_baru_0p70m_<jam>`, 3 sesi baru 0,7 m, tripod + waterpass; kriteria validasi: margin valid ≥80% piksel, median |residu| ≤ 5 mm, P95 ≤ 10 mm. **Belum dijalankan.**
- Keputusan yang menunggu: jumlah frame N final, preset depth, pita validitas final (config validity masih `pilot-sementara`).

## 10. Ketidakpastian / UNKNOWN

- H_fisik semua lubang: belum diukur. Waterpass: belum diukur.
- Identitas fisik lubang = nomor sesi (sementara); belum diverifikasi ada dua sesi dari lubang yang sama.
- Galat registrasi RGB–depth per sesi: belum diukur.
- Pencahayaan/kondisi per sesi pilot hanya "aspal kering, tidak tertutup"; detail lain belum dicatat.
- 16 sesi datar tanpa status: kelayakan UNKNOWN.
