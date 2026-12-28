# RENCANA-BIMBINGAN-BAB-1-5

> Disusun 2026-12-27; diperbarui setelah keputusan metodologi mahasiswa D1–D3 (belum persetujuan dosen). Dokumen kerja internal. Tidak mengubah naskah induk, kode, eksperimen, atau jadwal persetujuan.
> Konteks: dospem meminta draf sampai Bab V dalam satu kali peninjauan. **Belum diketahui** apakah hasil pilot saja cukup untuk draf tersebut; keputusan itu tetap pada dospem/mahasiswa.

## 1. Pemisahan tiga lapisan dokumen

| Lapisan | Status | Isi | Catatan |
|---|---|---|---|
| **Formal sempro (naskah induk)** | v121 live, belum direvisi | Bab I–III (+ daftar pustaka/lampiran) | Mengikuti arahan A+ setelah 4 keluaran ini ditinjau; tanpa angka pilot |
| **Draf internal berbasis pilot** | Bahan kerja, bukan hasil utama | Bab IV–V dengan angka pilot dari `a3-itk-01` dan `itk9-02`, ditandai jelas "PILOT/INTERNAL" | Hanya untuk latihan struktur, diskusi bimbingan, dan daftar tabel; tidak diklaim sebagai temuan skripsi |
| **Hasil utama** | **Belum ada** | Bab IV–V berbasis data utama, nested LOFO per lubang fisik, `V_eval`/imputasi final | Semua sel angka memakai penanda `[……]` sampai data utama dianalisis |

Aturan penulisan: angka pilot (59,84/59,14/60,18/59,65 dst.) **tidak boleh** masuk Bab I–III atau abstrak. Di draf internal Bab IV–V, setiap tabel pilot diberi label "PILOT — bukan hasil utama". Draf AI `AA` hanya sensitivitas historis.

**Keputusan mahasiswa yang sudah dibekukan (bukan persetujuan dosen):** D1 bidang referensi B2 periferal tetap `[400,880,210,510]` inklusif + dua refit global `|residu| < 5 mm` (SOR/voxel hanya cabang bidang; B2 tidak membatasi domain; asumsi lubang terpusat & jalan utuh ≥50% valid diperiksa tanpa hasil model); D2 `V_depth` → `V_eval` bersama untuk baseline, M1–M4, dan RF bila dipakai; tanpa imputasi kedalaman/geometri, hanya `σz` hilang diimputasi median latih fold sebelum standardisasi, dihitung ulang tiap fold; D3 `σz` dari stack asli, T frame aktual, valid finite & `z>0`, dukungan `max(3, ceil(T/2))`, ddof=0, mm, floating point, nol sah, tanpa pembagian akar T. LR tetap klasifikator utama; RF-M1–M4 masih dipertimbangkan sebagai pemeriksaan sensitivitas. E4/Fan tetap dihapus.

## 2. Struktur Bab IV (hasil dan pembahasan)

### 4.1 Deskripsi data dan kendali mutu
- Isi: jumlah sesi, jumlah lubang fisik terverifikasi, T per sesi, cakupan `V_depth` dan `V_eval`, proporsi imputasi σz di dalam/luar anotasi, daftar sesi dengan dukungan tidak memadai, jumlah titik `V_eval`, diagnostik bidang (kegagalan estimasi, dukungan periferal, fraksi kandidat, inlier refit).
- Sumber: artefak akuisisi + lembar identitas lubang fisik + log kendali mutu.
- Tabel: **T4.1** daftar sesi/lubang/T/cakupan `V_depth`/`V_eval`/imputasi; **T4.2** ringkasan domain dan imputasi σz; **T4.13** diagnostik bidang & asumsi 50% per sesi (bisa digabung T4.1).

### 4.2 Karakteristik fitur dan kolinearitas
- Isi: distribusi h, θ, κ, R, σz per kelas/lubang; korelasi antarf-fitur; indikasi kolinearitas (alasan LOO sekunder).
- Sumber: `metrics_per_session.csv`/fitur hasil eksperimen utama; untuk pilot hanya bila tersedia.
- Tabel: **T4.3** ringkasan fitur; **T4.4** matriks korelasi; **T4.5** VIF/kondisi (bila ada).

### 4.3 Kinerja model pada `V_eval` bersama
- Isi: IoU kelas lubang & F1 per lubang + makro, presisi, recall, AP untuk M1–M4 (LR utama) dan baseline terpisah; penyebut efektif; aturan kegagalan. RF-M1–M4 hanya tabel sensitivitas terpisah bila statusnya dibekukan, memakai `V_eval` sama.
- Tabel: **T4.6** skor per model (mean/median/IQR per lubang); **T4.7** skor per lubang (lampiran).
- Penting: baseline RANSAC bukan "efek fitur"; jangan bandingkan sebagai pipelines setara.

### 4.4 RQ1 — kontribusi gabungan geometri lokal
- Pertanyaan: `M2−M1` dan `M4−M3`.
- Tabel wajib: **T4.8** selisih berpasangan RQ1 (median, IQR, naik/seri/turun, CI bootstrap 95% eksploratif, jumlah lubang valid).
- Pembahasan: arah efek per lubang, pengaruh pencilan (tanpa mengklaim penyebab), M4−M3 sebagai "apakah geometri lokal masih menambah setelah h dan σz tersedia"; jangan klaim kesetaraan untuk selisih kecil.

### 4.5 RQ2 — kontribusi informasi temporal kedalaman
- Pertanyaan: `M3−M1` dan `M4−M2`.
- Tabel wajib: **T4.9** selisih berpasangan RQ2 (format sama).
- Pembahasan: kegagalan/kestabilan arah; `M4−M1` hanya ringkasan keseluruhan; **bukan atribusi σz**; σz tidak disamakan dengan galat sensor.

### 4.6 Analisis pendukung (tidak menjawab RQ baru)
- **T4.10** letak kesalahan: FP/FN tepi 2 dan 4 piksel vs nontepi per model terpilih.
- **T4.11** estimasi kedalaman maksimum dua masker pada bidang sama (selisih per lubang) + pembanding fisik bila layak.
- **T4.12** uji derau sintetis E3 terbatas M1/M2 (bila dijalankan).
- Catatan: tidak ada estimasi volume/tingkat keparahan; kedalaman maksimum bukan RQ utama.

### 4.7 Ringkasan dan keterbatasan hasil
- Validitas internal vs eksternal, keterbatasan satu perangkat/lingkungan, keterbatasan jumlah lubang fisik, sensitivitas terhadap imputasi dan bidang.

## 3. Struktur Bab V (kesimpulan dan saran)

- **5.1 Kesimpulan** — dua butir sepadan RQ, hanya dari tabel utama (bukan pilot): jawaban `M2−M1`, `M4−M3`, `M3−M1`, `M4−M2`; sertakan arah, ukuran, ketidakpastian, dan keterbatasan; jangan mengklaim kesetaraan bila selisih kecil.
- **5.2 Implikasi** — teoretis (bukti terbatas kontribusi kelompok fitur pada stereo pasif) dan praktis (konfigurasi masukan pada kondisi uji).
- **5.3 Batasan** — data ITK/OAK-D Lite, aspal kering, statis, satu lubang sasaran, tanpa klaim lintas perangkat/wilayah/dataset; σz bukan akurasi sensor; empat model tidak memisahkan θ/κ/R.
- **5.4 Saran** — perluasan data/perangkat/wilayah, protokol temporal multi-bingkai untuk E3, verifikasi identitas lubang fisik, tanpa menjanjikan hasil yang belum ada.

## 4. Bukti yang sudah tersedia vs masih harus dikumpulkan

| Kebutuhan Bab IV–V | Sudah tersedia (pilot) | Masih harus dikumpulkan/diputuskan (utama) |
|---|---|---|
| Struktur & daftar tabel | Ya (dokumen ini) | — |
| Angka pilot M1–M4 | Ya: `a3-itk-01` (ITK-11 LOSO, manual), `itk9-02` (ITK-9 LOSO manual OO; GROUP-8; AI AA sensitivitas) | Bukan pengganti hasil utama |
| Identitas lubang fisik | **Belum jelas**: 11 sesi pilot ≠ otomatis 11 lubang independen | Daftar ID lubang fisik + pemetaan sesi→lubang, termasuk kasus tumpang tindih visual |
| Data utama | Belum ada (target 20–30 lubang; angka rencana 10 sebagai batas perencanaan) | Akuisisi, anotasi manual, kendali mutu |
| Nested LOFO per lubang | Belum (pilot A3: LOSO per sesi; kode inti 1 tingkat) | Implementasi + verifikasi anti-kebocoran |
| Definisi σz & dukungan | Sudah dibekukan (D3): sumber stack, T frame aktual, valid finite & z>0, `n_i ≥ max(3, ceil(T/2))`, ddof=0, mm, floating point, median latih untuk imputasi | Integrasikan ke pipeline utama; verifikasi ulang imputasi/standardisasi per lipatan |
| Bidang referensi | Sudah dibekukan (D1): B2 periferal inklusif `[400,880,210,510]` + RANSAC awal (SOR+voxel hanya cabang bidang) + 2 refit global `|residu|<5 mm`; diagnostik per sesi | Implementasi utama mengikuti D1; verifikasi log kegagalan/dukungan periferal & pemeriksaan asumsi 50% |
| Domain `V_depth`/`V_eval` | Sudah dibekukan (D2); pilot: `V`≈`V_depth`, `eval_mask`≈`V_eval`; hanya σz hilang diimputasi | Bekukan protokol numerik `V_depth`; verifikasi `compute_features` untuk fitur lokal hilang; laporkan cakupan & imputasi; cek perubahan ukuran jendela |
| Baseline RANSAC | Belum lengkap di kode inti | Implementasi + ambang dari latih; dievaluasi pada `V_eval` sama |
| Metrik lengkap (AP, bootstrap, aturan kegagalan) | Sebagian di artefak pilot | Hitung untuk data utama |
| Analisis pendukung (letak kesalahan, kedalaman maksimum, E3) | Perlu dicek ketersediaan artefak; E3 M1/M2 belum tentu ada | Jalankan setelah data utama siap |
| Registrasi RGB–depth | Belum terverifikasi | Verifikasi |
| Angka untuk Bab V | Tidak boleh dari pilot | Hanya setelah analisis utama |

## 5. Jawaban singkat: apakah pilot cukup untuk draf sampai Bab V?

- **Cukup untuk draf internal eksploratif**: kerangka Bab IV–V, daftar tabel, ilustrasi format, dan bahan diskusi bimbingan dengan label PILOT.
- **Tidak cukup untuk Bab IV–V formal/hasil utama**: pilot memakai LOSO per sesi (bukan nested per lubang fisik), identitas lubang fisik belum terverifikasi, arah efek tidak stabil, beberapa artefak belum lengkap, RF masih dipertimbangkan.
- Status: `PENDING_DECISION` — tanyakan ke dospem apakah draf berbasis pilot diterima untuk satu kali peninjauan; siapkan dua versi (internal pilot vs kerangka hasil utama berisi tabel kosong/penanda).

## 6. Agenda bimbingan satu kali tinjau (usulan bahan)

1. Ringkasan keputusan A+ dan 4 pasangan RQ (halaman 1).
2. Bab I–III versi A+ (teks di `USULAN-TEKS-A-PLUS.md`).
3. Draf Bab IV–V internal pilot + tabel utama berpenanda `[……]`.
4. Lembar status: D1–D3 sudah dibekukan mahasiswa (bukan persetujuan dosen); sisa terbuka: pembekuan protokol numerik `V_depth`, prosedur pemeriksaan asumsi 50%, daya uji, daftar kandidat/aturan seri parameter geometri, identitas lubang fisik, implementasi nested LOFO, status RF sensitivitas & E3 M1/M2, jumlah data utama.
5. Batas klaim: tanpa E4/Fan, tanpa klaim lintas dataset, tanpa angka pilot di Bab I–III.

## 7. Risiko yang harus disebut saat bimbingan

- Arah efek pilot tidak stabil (mis. M3−M1 berubah tanda bila L10/L12 disisihkan dari ringkasan diagnostik); keduanya tetap di hasil utama.
- ITK-9 dan GROUP-8 adalah subset/skema berbeda, bukan replikasi independen.
- Sesi pilot tumpang tindih secara visual; daya uji tidak boleh diklaim darinya.
- Perbedaan pipeline LR vs baseline RANSAC tidak boleh dibaca sebagai efek fitur.
- Selisih kecil bukan bukti kesetaraan.
