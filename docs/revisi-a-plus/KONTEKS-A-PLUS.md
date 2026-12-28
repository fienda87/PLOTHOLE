# KONTEKS-A-PLUS

> Diperbarui: 2026-12-27. Status: **dokumen kerja internal**. Bukan naskah proposal. Jangan diperlakukan sebagai persetujuan dosen.
> Tujuan file: memberi konteks sesi OpenCode berikutnya tanpa bergantung riwayat chat.

## 1. Pilihan mahasiswa (terkunci untuk pekerjaan ini)

- Arah kerja: **A+** (nama kerja internal, bukan istilah judul/narasi akademik).
- Keputusan 27 Des 2026: **keluarkan seluruh E4/Fan eksternal** untuk semua model (M1–M4). Tidak ada dataset eksternal pengganti. Tidak ada Fan/transfer/LODO. Arsip/kode/hasil Fan lama tetap disimpan; artikel Fan/Eggen & Fan boleh disitasi sesuai relevansi.
- Data segmentasi: hanya rekaman OAK-D Lite di sekitar ITK, anotasi manual mahasiswa.
- Validasi: silang internal per lubang fisik; pilot dipisah dari data utama; E3 derau sintetis tetap analisis pendukung pada data sendiri.
- Draf anotasi AI (catatan pilot) = sensitivitas historis saja.
- Tidak ada klaim validasi lintas perangkat/wilayah/dataset.
- M3 sudah pernah dijalankan (A3). Tidak perlu mengulang. Jangan sentuh naskah induk/kode/eksperimen/commit.

### 1a. Keputusan metodologi mahasiswa, 27 Des 2026 (mengikat pekerjaan dokumentasi; BUKAN persetujuan dosen)

**D1 — Bidang referensi: B2 periferal tetap + dua refit global (mengikuti A2-P1/A3).**
- Grid kedalaman 1280 × 720. B2 tengah = `[400, 880, 210, 510]` (x0, x1, y0, y1), inklusif.
- Kandidat awal RANSAC = titik valid di luar B2. SOR + voxel hanya pada cabang estimasi bidang (cloud kandidat), bukan pada fitur/domain segmentasi.
- RANSAC menghasilkan bidang awal; orientasi ke kamera. Refit global memakai seluruh titik valid dengan `|residu| < 5 mm` (ketat, bukan ≤) terhadap bidang berjalan, dua iterasi.
- B2 tidak membatasi domain segmentasi. Semua model memakai bidang referensi sama. Tidak memilih bidang dari GT/skor sesi uji; tidak otomatis ganti metode per sesi. Catat kegagalan estimasi & dukungan periferal.
- Asumsi akuisisi: lubang terpusat, jalan utuh sedikitnya 50% piksel valid; prosedur pemeriksaan tidak bergantung hasil model.
- **Verifikasi kode:** `experiments/a1_random_forest/run_experiment.py` baris 97–111 dan `experiments/a2_adaptive_surface/surface_models.py` baris 64–140 memakai batas inklusif `xs >= x0 & xs <= x1 & ys >= y0 & ys <= y1`; `peripheral_refit_iters = 2`; ambang refit 0,005 m; loop berhenti jika titik terpilih < 50; `experiments/a3_uncertainty/run_a3.py` memakai cache A1 dan memeriksa kecocokan box/refit/win/min_points (baris 180–183) — A3 tidak melakukan fitting bidang terpisah. SOR/voxel hanya di `P.preprocess` cloud periferal; fitur dihitung pada seluruh `V`.

**D2 — Domain evaluasi bersama.**
- `V_depth` = titik yang memenuhi validitas kedalaman, margin, dan rentang kedalaman sesuai protokol yang akan dibekukan (nilai pilot: finite, 0,05 < z < 3,0 m; margin_l=250, margin_r=200, margin_t=0, margin_b=0 inklusif; pita z dari median kotak zmed_box `[250,1079,120,600]`: `[zmed−0,2, zmed+0,15]` m).
- `V_eval` = titik `V_depth` dengan `h, θ, κ, R` tersedia dan finite. `V_eval` identik untuk baseline, M1, M2, M3, M4, dan RF bila dipakai sebagai pemeriksaan sensitivitas.
- Tidak imputasi kedalaman mentah; tidak imputasi fitur geometri lokal yang tidak valid; titik dengan fitur lokal hilang dikeluarkan konsisten dari semua konfigurasi.
- Hanya `σz` yang hilang: titik dipertahankan, diimputasi median σz teramati dari sampel latih fold terkait; imputasi sebelum standardisasi; statistik imputasi + standardisasi dihitung ulang per fold latih termasuk fold dalam; tidak mengimputasi seluruh sesi yang kehilangan data temporal.
- Laporkan cakupan `V_depth`, `V_eval`, proporsi imputasi per sesi, termasuk di dalam dan di luar anotasi; pastikan perubahan ukuran jendela tidak membuat perbandingan skor pada cakupan titik tidak sebanding.
- **Verifikasi kode pilot:** `V` A1 (`run_experiment.py` baris 88–95) setara `V_depth`; `eval_mask_for` (`segment.py` baris 159–163) = `V` ∧ finite `h, theta, kappa, roughness`, setara `V_eval`; `V_px` dan `eval_px` dilaporkan di metadata A1; A3 memakai `eval_mask` yang sama untuk semua model. Perilaku `compute_features` untuk fitur lokal hilang masih perlu diverifikasi saat integrasi.

**D3 — Definisi variasi temporal kedalaman σz (dibekukan mengikuti protokol A3).**
- Sumber: `depth_frames.npy` atau stack asli ekuivalen. `T` = jumlah frame aktual sesi. Valid: finite dan `z > 0`. Dukungan minimum `max(3, ceil(T/2))`. Simpangan baku populasi `ddof=0`, satuan mm, floating point, dihitung terhadap rata-rata bacaan valid. `σz=0` sah bila dukungan cukup.
- Median kedalaman tetap untuk point cloud. Jangan membagi σz dengan akar jumlah frame. Jangan menyamakan σz dengan galat kedalaman fisik atau ketidakpastian median.
- Ambang dukungan 50% adalah keputusan operasional penelitian; bukan standar universal dan bukan nilai optimal tanpa bukti.
- **Verifikasi kode:** `experiments/a3_uncertainty/run_a3.py` `temporal_block` (baris 218–225) dan `temporal_stack` (228–276): stack uint16 mm → float64; valid finite & >0; `np.nanstd(ddof=0)`; dukungan `max(3, (n+1)//2)`; mask dukungan; `depth_std.npy` dibandingkan bila ada; median stack dicocokkan dengan `depth_median.npy`.

**Status RF:** LR tetap klasifikator utama. RF-M1 sampai RF-M4 masih berstatus **pemeriksaan sensitivitas yang sedang dipertimbangkan** (belum dibekukan; bukan fokus utama). E4/Fan dan eksperimen lintas dataset tetap dikeluarkan dari rancangan utama.

## 2. Sumber yang dibaca (sesi ini)

- Prompt kerja: `C:\Users\acerr\Downloads\Prompt-OpenCode-Revisi-A-Plus (1).md` (27 Des 2026 00:06).
- Peta revisi: `C:\Users\acerr\Downloads\Peta-Revisi-A-Plus (1).md` (27 Des 2026 00:06).
- Kajian literatur terarah: `C:\Users\acerr\Downloads\Kajian-A-Plus.md` (26 Des 2026). Bahan kerja internal; klaim paper perlu verifikasi sumber primer sebelum jadi sitasi.
- Referensi RIS: `C:\Users\acerr\Downloads\Referensi-A-Plus.ris` (11 entri).
- Naskah acuan lokal: `C:\Users\acerr\Downloads\sempro-bab1-3-v89 (5).docx` (SHA-256 diberi di prompt: `6c8ed1a38aa9d9ad02cdcdaac78b1a80152c6f42cb2387af8ba3d7bd72a25df2`; hash tidak dihitung ulang di sesi ini). Penanda isi cocok v120/v121: 1.2 butir kedua = penghilangan satu fitur; 2.10.2 = kedalaman maksimum; 3.3.8 = tujuh konfigurasi; 3.3.10 = dua masker + pembanding fisik bersyarat. Teks proxy dibaca dari `C:\Users\acerr\AppData\Local\Temp\opencode\vb1.txt`, `v_b2.txt`, `v_b3.txt` (ekstrak v120).
- Repo konteks: `research-context/CURRENT-STATE.md`, `KONTEKS-SKRIPSI.md`, `METODOLOGI-AKTUAL.md`, `HASIL-EKSPERIMEN.md`, `LITERATUR-RESEARCH-GAP.md`, `DATASET-ACQUISITION.md`.
- Vault kanonik: `Notes/tugas-akhir/konteks-skripsi-v6.md`, `outline-skripsi-v6.md` (23 Des, masih desain A–D).
- Artefak eksperimen: `experiments/a3_uncertainty/runs/a3-itk-01/{summary.json,report.md,config.json}`; `experiments/itk9_annotation_audit/runs/itk9-02/{summary.csv,contrasts.csv,report.md,config.json}`.
- Tidak ditemukan: `docs/` di repo, `AGENTS.md` di root repo, `Perbandingan-M1-M4-ITK.md` (tidak ada di Downloads/vault). Konsekuensi: kontrol angka pakai prompt + summary artefak.

## 3. Fakta pilot (hanya konteks pengembangan; bukan hasil utama)

Sumber angka kontrol: prompt kerja + `a3-itk-01/summary.json` + `itk9-02/summary.csv`. Makna kode A3: H0=M1(h), D0=M2(h,θ,κ,R), H1=M3(h,σz), D1=M4(h,θ,κ,R,σz). G0/G1/G2 baseline geometris (threshold h / h+α·σz).

**Tabel A — IoU makro (%) kontrol (bukan hasil utama)**

| Skema | M1 (H0) | M2 (D0) | M3 (H1) | M4 (D1) |
|---|---:|---:|---:|---:|
| ITK-11 LOSO, manual (A3, 11 sesi) | 59,84 | 59,14 | 60,18 | 59,65 |
| ITK-9 LOSO, manual OO (audit, 9 sesi, tanpa L09/L13) | 64,87 | 64,65 | 65,17 | 65,49 |
| ITK-9 GROUP-8, manual OO, bobot kelompok | 68,74 | 68,29 | 68,66 | 68,71 |
| ITK-9 LOSO, draf AI AA (sensitivitas) | 66,89 | 66,73 | 68,05 | 68,00 |

Catatan pembacaan:
- ITK-11 A3: selisih IoU mean (pp) D1−D0 = +0,514 (median 0,0; menang/seri/kalah 5/1/5); H1−H0 = +0,340 (median 0,0; 5/1/5). Presisi turun, recall naik pada D1−D0 dan H1−H0. Pengaruh L10/L12 besar (influential). Δ bukan bukti konsisten.
- Pada ITK-11, M3−M1 = +0,34 pp; tapi menjadi −0,34 pp bila L10/L12 disisihkan dari ringkasan diagnostik (kedua sesi tetap di hasil utama). Arah efek berbeda per sesi.
- ITK-9 subset tanpa L09/L13 (pelatihan tersendiri). GROUP-8 menahan L10+L12 bersama karena tumpang tindih visual. Bedakan bobot sesi vs kelompok.
- Draf AI = sensitivitas historis, bukan GT utama.
- Jangan tulis angka pilot sebagai hasil utama / bukti sampel utama / masuk Bab I–III.

## 4. Usulan metode A+ (rancangan; belum dijalankan penuh)

### 4.1 Objek tetap
Segmentasi biner per titik lubang vs bukan lubang pada point cloud OAK-D Lite; stereo pasif statis di tripod; aspal kering; satu lubang sasaran per pengamatan; keluaran utama label tiap titik valid. RGB untuk anotasi manual + registrasi saja. Regresi logistik linear tanpa interaksi; L2 α=0,01; intersep bebas penalti; ambang P≥0,5; tanpa bobot kelas. Baseline RANSAC+ambang h terpisah. Tanpa DL/fusi RGB/ambang adaptif/volume sebagai fokus baru. RF bukan klasifikator utama; RF-M1–M4 masih dipertimbangkan sebagai pemeriksaan sensitivitas (lihat §1a).

### 4.2 Matriks model (nama baru naskah; kode A3 dalam kurung)

| Nama | Kode A3 | Fitur | Keterangan |
|---|---|---|---|
| M1 | H0 | h | model dasar |
| M2 | D0 | h, θ, κ, R | geometri lengkap (setara D lama) |
| M3 | H1 | h, σz | dasar + temporal |
| M4 | D1 | h, θ, κ, R, σz | geometri lengkap + temporal |

Pemetaan ini khusus A3. Kode M1–M4 di eksperimen permukaan A2 bisa beda arti — jangan campur. Jangan ubah nama/isi file eksperimen lama.

### 4.3 Dua rumusan masalah/tujuan (usulan)

- RQ1 (kontribusi gabungan geometri): perubahan IoU/F1 ketika θ,κ,R ditambahkan bersama pada model h, baik tanpa maupun dengan σz. Selisih: `M2−M1`, `M4−M3`.
- RQ2 (kontribusi temporal): perubahan IoU/F1 ketika σz ditambahkan pada model h saja dan pada model geometri lengkap. Selisih: `M3−M1`, `M4−M2`.
- `M4−M1` hanya ringkasan keseluruhan (bukan atribusi σz / bukan atribusi geometri).
- Pertanyaan utama = kontribusi kelompok informasi. Empat model tidak memisahkan efek masing-masing θ,κ,R dan tidak menguji penghilangan h.

### 4.4 Definisi operasional σz (dibekukan 27 Des 2026; lihat D3)

- σz = simpangan baku populasi (ddof=0) kedalaman valid antarbingkai pada piksel terdaftar yang sama, kamera/objek diam; sumber `depth_frames.npy`/stack asli ekuivalen; T = jumlah frame aktual.
- Satuan mm; floating point; kedalaman valid hanya bila finite dan `z > 0`; dihitung terhadap rata-rata bacaan valid.
- Dukungan: `n_i >= max(3, ceil(T/2))`. T=30 → perlu 15 bacaan. Dukungan 50% = keputusan operasional, bukan standar universal/nilai optimal.
- σz nol sah jika dukungan cukup. Jangan membagi σz dengan akar jumlah frame; jangan samakan dengan galat fisik atau ketidakpastian median.
- Titik tanpa kedalaman valid: keluar dari `V_depth` (bukan imputasi).
- Titik di `V_eval` dengan geometri lengkap tetapi σz hilang: **hanya σz** = median σz teramati sampel latih fold terkait, sebelum standardisasi; dihitung ulang tiap fold latih termasuk fold dalam. Tanpa imputasi seluruh sesi. Laporkan cakupan `V_depth`, `V_eval`, proporsi imputasi.
- Median membentuk point cloud/geometri; rangkaian depth antarbingkai membentuk σz; dicocokkan lewat indeks piksel. Jangan hitung σz dari satu peta median.

### 4.5 Konsekuensi desain yang harus konsisten

- Satu domain evaluasi `V_eval` untuk baseline, M1–M4 (dan RF bila dipakai sebagai pemeriksaan sensitivitas). `V_eval` diturunkan dari `V_depth` + ketersediaan finite `h, θ, κ, R`; jangan mengecilkan domain hanya karena σz hilang.
- Satu kebijakan bidang referensi untuk semua model: B2 periferal tetap + dua refit global (D1), sesuai pilot A3. B2 tidak membatasi domain segmentasi. Jangan pilih bidang dari GT/skor uji; catat kegagalan/diagnostik.
- LR: semua varian pakai indeks sampel latih yang sama per lipatan. Standardisasi/imputasi dipelajari dari latih saja.
- Nested LOFO per lubang fisik untuk rancangan utama jika parameter masih dipilih. Pilot A3 LOSO per sesi (LR fixed, inner hanya G1/G2) — jangan disebut nested per lubang.
- Laporan: IoU/F1 makro per lubang, presisi, recall, AP; selisih berpasangan 4 pasang; median, IQR, naik/seri/turun; CI bootstrap 95% median selisih (eksploratif, resampling lubang) jika dipakai; laporkan kegagalan/penyebut efektif.

## 5. Keputusan yang sudah dibekukan mahasiswa (27 Des 2026) vs masih terbuka

**Sudah dibekukan (keputusan mahasiswa; belum persetujuan dosen):** D1 bidang B2 + 2 refit global; D2 domain `V_depth`/`V_eval` + kebijakan imputasi σz; D3 definisi σz. E4/Fan tetap dihapus. LR tetap utama; RF-M1–M4 statusnya masih dipertimbangkan sebagai pemeriksaan sensitivitas.

**Masih terbuka sebelum uji utama / penyuntingan final:**

1. **Pembekuan protokol numerik `V_depth`**: nilai margin/pita/rentang pilot (finite, 0,05<z<3,0 m; margin 250/200/0/0; pita z `[zmed−0,2, zmed+0,15]` m) perlu ditetapkan sebagai protokol final; verifikasi perilaku kode saat fitur lokal hilang; pastikan perubahan ukuran jendela tidak membandingkan cakupan titik tak sebanding.
2. **Prosedur pemeriksaan asumsi 50%**: asumsi lubang terpusat & jalan utuh ≥50% piksel valid harus diperiksa tanpa bergantung hasil model; implementasi/log belum terverifikasi di kode; justifikasi ambang 50% sebagai keputusan operasional (bukan standar universal/optimal).
3. **Perencanaan daya uji**: rujukan `M4−M2` (utama) dan `M2−M1`; definisi `δ` dan `s_d` pada pasangan lubang fisik; jangan klaim daya uji dari pilot.
4. **Pemilihan parameter geometri bersama**: rumus rata-rata IoU makro 4 varian berbobot sama di validasi dalam sudah diusulkan; daftar kandidat dan aturan seri belum dibekukan; satu set terpilih dipakai semua varian di lipatan luar.
5. **E3 (derau sintetis)**: batasi M1/M2 bila hanya peta median yang diberi derau; protokol rangkaian bingkai untuk M3/M4 belum ada; apakah E3 tetap dijalankan belum final.
6. **Identitas lubang fisik**: 11 sesi pilot bukan otomatis 11 lubang independen; perlu daftar ID fisik + pemetaan sesi→lubang.
7. **Implementasi nested LOFO per lubang fisik**: desain sudah diputuskan, kode inti masih 1 tingkat (LOFO per sesi/kelompok); pilot A3 = LOSO per sesi, bukan nested per lubang.
8. **Sinkronisasi ambang P≥0,5**: kode `segment.py` sudah `>=0.5`; naskah 2.8/3.3.5 harus diselaraskan.
9. **RF-M1–M4 sebagai pemeriksaan sensitivitas**: apakah dipakai, bagaimana definisi input/model dan pelaporannya; tetap bukan klasifikator utama dan tidak mengubah RQ.
10. **Draf Bab IV–V untuk bimbingan**: draf internal pilot berlabel vs kerangka hasil utama `[……]`; apakah pilot cukup untuk satu kali peninjauan adalah keputusan dospem.

## 5b. Rekomendasi untuk keputusan yang masih terbuka (bukan persetujuan dosen)

| # | Isu | Rekomendasi | Alasan |
|---|---|---|---|
| 1 | Protokol `V_depth` | Bekukan nilai pilot sebagai protokol awal; tambahkan pengujian sensitivitas ukuran jendela yang melaporkan cakupan `V_eval` dan skor pada cakupan sebanding | Transparan; mencegah perbandingan skor pada domain berbeda |
| 2 | Pemeriksaan asumsi 50% | Buat pemeriksaan berbasis validitas kedalaman saja untuk proporsi piksel valid total/di luar B2; dokumentasikan sebagai asumsi operasional; jangan memilih bidang dari GT | Memenuhi syarat "tidak bergantung hasil model"; 50% bukan standar universal |
| 3 | Daya uji | Rujukan utama `M4−M2`, pembanding `M2−M1`; hitung `δ`, `s_d` dari unit lubang fisik terverifikasi | Searah dua tujuan; pilot tak boleh diklaim daya ujinya |
| 4 | Parameter geometri | Rata-rata IoU makro M1–M4 berbobot sama pada validasi dalam; satu set per lipatan luar; tetapkan daftar kandidat & aturan seri sebelum uji utama | Netral antarvarians; nested LOFO tetap |
| 5 | E3 | Batasi M1/M2 bila hanya peta median yang diberi derau; nyatakan M3/M4 tidak diuji E3 sampai ada protokol rangkaian bingkai | Menghindari klaim yang tidak didukung |
| 6 | Identitas lubang fisik | Susun daftar ID fisik + pemetaan sesi→lubang sebelum data utama | Unit independen = lubang fisik |
| 7 | Nested LOFO | Implementasikan nested per lubang fisik; laporkan LOSO pilot hanya sebagai pilot | Semua rekaman lubang sama wajib satu kelompok |
| 8 | Ambang LR | Bekukan `P ≥ 0,5`; samakan 2.8, 3.3.5, dan `segment.py` | Konsisten draf dan kode |
| 9 | RF sensitivitas | Tunda keputusan; bila dipakai, jalankan pada `V_eval` yang sama dan laporkan terpisah dari hasil utama | Status masih dipertimbangkan; LR tetap utama |
| 10 | Draf Bab IV–V | Siapkan draf internal pilot berlabel + kerangka hasil utama `[……]`; tanyakan dospem | Pilot belum memadai sebagai hasil utama |

## 6. Beda dokumen lama vs kondisi sekarang

| Dokumen lama | Kondisi sekarang |
|---|---|
| `konteks-skripsi-v6.md` / `outline-skripsi-v6.md` (23 Des): RQ A–D, LOO, E4 Fan, tanpa σz | A+ (27 Des): M1–M4, σz, E4 dihapus, LOO sekunder |
| `CURRENT-STATE.md` (25 Des): "eksperimen metode dihentikan sementara", A3 belum ada | A3 `a3-itk-01` sudah jalan (status penuh, 11 sesi); ITK-9 audit jalan |
| `research-context/*.md` (25 Des): desain A–D, E4 sebagai rencana | Perlu ditandai usang parsial untuk desain; fakta sensor/pilot/artefak masih valid |
| Naskah v120/v121: 1.2 penghilangan satu fitur, 3.3.8 tujuh konfigurasi A–D+LOO, 3.3.12 E4 Fan, 3.3.13 antarmuka | Harus direvisi ke M1–M4, hapus E4, 3.3.12 antarmuka |
| `segment.py`: varian A–D saja, LOFO per grup, tanpa σz | Implementasi A3 ada di `experiments/a3_uncertainty/run_a3.py` (terpisah, tidak ubah kode inti) |
| `features.py` lokal: h,θ,κ,R; validity config pilot | Belum ada σz di pipeline inti; A3 menghitung sigma sendiri |

## 7. Batas klaim (wajib dijaga)

- Arah A+ = pilihan mahasiswa, bukan persetujuan dosen.
- Pilot = bukti pengembangan eksploratif; arah efek kecil/tidak stabil; bukan bukti sampel utama.
- σz bukan galat absolut, bukan akurasi sensor, bukan probabilitas kelas, bukan ketidakpastian median.
- Pembacaan stabil bisa tetap bias.
- Empat model M1–M4 tidak memisahkan efek masing-masing θ,κ,R dan tidak menguji penghilangan h.
- Tanpa klaim "pertama", "belum pernah", tanpa angka rekaan.
- Fu dkk. (2026): motivasi masalah disparitas/kegagalan; bukan sumber rumus σz / eksperimen OAK-D / bukti manfaat σz.
