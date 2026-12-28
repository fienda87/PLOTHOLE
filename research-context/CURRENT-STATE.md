# CURRENT-STATE

> Diperbarui: 2026-12-25. Baca file ini pertama, lalu 5 file lain di folder ini. Naskah acuan: Google Doc `sempro-bab1-3-v89` (ID `1ve4OJFeym_DvGYGhpp0_x9o475_rpm7S_tCBg8D_m60`) **v121**, 77 hlm lokal, 24 Des 2026. Kode: repo `C:\Users\acerr\Documents\skripsi-pothole`, commit `e21799c` + modifikasi lokal belum di-commit.

## 1. Posisi penelitian saat ini

Seminar proposal (Bab I–III) untuk arah **segmentasi biner 3D lubang jalan per titik dengan fitur geometri lokal (h, θ, κ, R) pada point cloud OAK-D Lite**, dievaluasi lewat ablasi fitur terhadap IoU/F1. Naskah v121 live dan sinkron dengan kode pada level metodologi. Eksperimen metode **dihentikan sementara** (keputusan mahasiswa 24 Des); fokus = akuisisi data (karakterisasi bidang datar + pilot lubang). Belum ada hasil ablasi pada data utama — semua klaim gap masih ter-hedge.

## 2. Naskah

- v121 (24 Des): Bab 1 (2 rumusan, 2 tujuan, batasan 1.5 a–k), Bab 2 (16 studi Tabel 2.1; Tabel 2.2 matriks celah; 2.10.1 metrik; 2.10.2 kedalaman maksimum Pers. 2.16; 2.11 gap), Bab 3 (3.3.1–3.3.13; Tabel 3.1 9 baris; 3.2 11 baris; 3.3 jadwal Des 2026–Apr 2027). 595 blok, 26 tabel, 20 gambar, 15 rumus OMML.
- TOC/Daftar Gambar/Tabel sengaja stale sampai remap akhir. Judul di sampul masih placeholder `[Judul Tugas Akhir]`.
- Daftar Pustaka diisi user via Mendeley; masih kurang **Guo dkk. (2021)** dan **Varma & Simon (2006)** (sudah disitasi di 3.3.7/2.x).

## 3. Metode yang benar-benar terimplementasi (kode)

Terverifikasi di repo: akuisisi DepthAI + gerbang mutu (drift/tilt); median multiframe host; validitas piksel (margin+pita kedalaman, config `pilot-sementara`); SOR+voxel pada cabang bidang (lokal 24 Des); RANSAC bidang 2-pass + refit SVD + view_origin; fitur h/θ/κ/R jendela 31 px min 200 titik; regresi logistik IRLS (L2 0,01, intersep tanpa penalti, standardisasi data latih, subsample 30rb/fold); baseline h>5 mm 8-arah; LOFO 1 tingkat; IoU/P/R/F1; `depth_summary`/`depth_compare` (H, P95, Δ) — belum terhubung CLI.

**Belum ada di kode**: nested LOFO, pemetaan sesi→lubang, varian leave-one-out (hanya A–D), AP/bootstrap/Spearman, analisis pita tepi 2/4 px, RANSAC periferal, pengukuran registrasi RGB–depth, E3 derau sintetis baru, LODO dua arah, Random Forest (hanya cache fitur).

## 4. Temuan eksperimen terpenting

1. E2 (`TERVALIDASI`): σ 1 px = 2,05 / 2,71 / 6,49 mm @0,51/0,70/0,85 m; derau common-mode; → jarak kerja ≤ 0,7 m; t_hole 5 mm ≈ 2σ @0,7 m.
2. Pilot audit 24 Des (`PILOT_FINDING`): baseline RANSAC IoU 0,045–0,840; bidang RANSAC jatuh ke dasar cekungan di L03/L09/L14; outlier depth di tepi frame; beberapa poligon menyentuh tepi frame.
3. Uji asap Fan eksternal 20 Des (`EKSPLORATIF`, stdout saja): LOFO A 0,801 → D 0,835; LODO menurun saat menambah θ; Spearman κ–R 0,83.
4. Eksperimen era volume (B0/B1/E1/OFAT) `TIDAK BERLAKU` untuk arah baru; disimpan sebagai bukti historis.

**Sudah terbukti**: gerbang akuisisi bekerja (batch invalid tertangkap); fitur terhitung pada data nyata (cache A1); pipeline LOFO jalan pada sintetis + eksternal. **Masih hipotesis**: nilai tambah θ/κ/R pada data utama (RQ1/RQ2), kebutuhan RANSAC periferal, kecukupan LR (A1 belum berjalan).

## 5. Keputusan belum final

- **A1** RF: terhenti di cache; **A2** RANSAC periferal: kandidat perbaikan preprocessing, belum diuji; **A3** uncertainty-aware: kandidat kontribusi tambahan, di luar judul kandidat; **A4** boundary refinement: menunggu karakteristik kesalahan; **C** fusi RGB+geometri: alternatif, belum diputuskan. Jangan tetapkan arah/judul baru tanpa keputusan eksplisit mahasiswa.
- Menunggu dosen: volume (Opsi 1/2), DL hybrid, kedalaman maksimum vs mistar sebagai target, tanggal pasti sempro (6–10 Jan 2027), persetujuan RQ/jumlah sampel.
- PILOT: 11 sesi pilot belum final; H_fisik belum diukur; config validitas `pilot-sementara`; parameter (31 px, 200, 5 mm, 5 mm) = nilai awal, bukan hasil pemilihan.

## 6. Masalah / blocker saat ini

1. Bidang referensi jatuh ke dasar cekungan pada sebagian pilot → perbaikan preprocessing mendesak sebelum ablasi.
2. Poligon sentuh tepi frame + artefak tepi → definisi ulang ROI/margin atau akuisisi ulang.
3. ID lubang fisik = nomor sesi (sementara); H_fisik/waterpass kosong semua di `catatan.md`.
4. `b1_rerun.json` tidak JSON-valid (NaN); blok orientation `noise_scaling.json` usang.
5. LOFO kode = per sesi, bukan per lubang → nested LOFO harus dibuat sebelum analisis final.
6. README repo masih arah volume → menyesatkan pembaca baru.

## 7. Batasan perangkat keras

OAK-D Lite stereo pasif (tanpa IR projector → butuh tekstur; piksel tak cocok = titik hilang); baseline 75 mm; depth 1280×720 selaras RGB; akurasi pabrikan <2% <3 m @480p; laptop CPU saja (RANSAC+SOR+voxel ~1–3 s per frame di Python; DL cadangan hanya MLP ~700 parameter).

## 8. Eksperimen terakhir & berikutnya

- **Terakhir**: cache fitur A1 RF pada 11 sesi pilot (25 Des); sebelum itu uji asap Fan (20 Des) dan pilot GT (24 Des).
- **Berikutnya (urutan)**: (1) 3 sesi bidang datar baru 0,7 m dengan kriteria margin ≥80% / med|r| ≤ 5 mm / P95 ≤ 10 mm; (2) isi H_fisik + waterpass pilot; (3) keputusan kelayakan pilot; (4) perbaikan bidang referensi (RANSAC periferal) → fitur ulang; (5) ablasi A–D + LOO pada data utama; (6) analisis kesalahan tepi + kedalaman maksimum; (7) E3 derau sintetis baru; (8) validasi eksternal Fan formal (LOFO internal + LODO).
- Eksperimen berat dilarang dijalankan ulang otomatis oleh agen; menunggu instruksi mahasiswa.

## 9. Pertanyaan metodologi terbuka

1. Apakah LR cukup atau perlu RF pembanding (A1) sebelum ablasi final?
2. Bagaimana menangani piksel GT di area depth invalid (L08/L09/L13/L14) — buang piksel vs buang sesi vs akuisisi ulang?
3. Nested LOFO: lipatan dalam memilih parameter mana saja (t_hole? α? jendela?) — naskah belum merinci.
4. Bagaimana mengukur galat registrasi RGB–depth (toleransi median ≤2 px, P95 ≤4 px di naskah)?
5. Definisi final pita validitas (config pilot → final)?
6. Apakah pilot 11 sesi dipakai sebagai data latih/uji atau hanya penyetelan?

## 10. Peta file konteks lain (folder `research-context/`)

| File | Fungsi |
|---|---|
| `KONTEKS-SKRIPSI.md` | Identitas, judul kandidat, riwayat arah, keputusan berlabel, batasan a–k, target sempro |
| `METODOLOGI-AKTUAL.md` | Per komponen: proposal vs kode vs konfigurasi terakhir vs ketidaksesuaian; parameter numerik + satuan |
| `HASIL-EKSPERIMEN.md` | Kronologi eksperimen + angka + status TIDAK BERLAKU/TERVALIDASI/EKSPLORATIF/PILOT_FINDING |
| `DATASET-ACQUISITION.md` | Spesifikasi sensor, konfigurasi, tabel 11 sesi pilot + 23 sesi datar, anotasi, UNKNOWN |
| `LITERATUR-RESEARCH-GAP.md` | 16 studi telaah + literatur metode, kandidat gap G1–G6 status bukti, klaim yang dicabut |

## 11. Aturan interaksi untuk agen AI yang membaca paket ini

- Jangan mengubah source code, data mentah, anotasi, proposal, tanpa instruksi eksplisit.
- Jangan jalankan ulang eksperimen; jangan commit otomatis; jangan masukkan kredensial.
- Bedakan `CONFIRMED_BY_SUPERVISOR` vs `STUDENT_DECISION` vs `AI_RECOMMENDATION` vs `PILOT_FINDING` vs `PENDING_DECISION` — rekomendasi AI ≠ persetujuan dosen.
- Jangan mengarang referensi/DOI/angka; tandai `UNKNOWN` bila tidak terdokumentasi.
- Jangan menetapkan judul/arah baru tanpa keputusan eksplisit mahasiswa.
