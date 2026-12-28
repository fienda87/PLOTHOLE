# KONTEKS-SKRIPSI

> Diperbarui: 2026-12-25. Kode acuan: repo `skripsi-pothole` commit `e21799c` (2026-12-20) + modifikasi lokal belum di-commit (`features.py`, `segment.py`, `annotate.py`, 2026-12-24). Naskah acuan: Google Doc `sempro-bab1-3-v89` **v121** (2026-12-24), 77 hlm lokal.
> Sumber utama: vault `fienda/Notes/tugas-akhir/konteks-skripsi-v6.md` (23 Des), `outline-skripsi-v6.md` (23 Des), `2026-12-20-konversi-docx-sempro.md` (log Putaran 1–50), teks v120/v121.

## 1. Identitas penelitian

- Mahasiswa: Risky Alfienda, NIM 11231087.
- Program studi: Informatika, Institut Teknologi Kalimantan (ITK), S-1.
- Jenis dokumen aktif: naskah seminar proposal Bab I–III (Bab IV–V masih placeholder template).
- Target seminar proposal: 6–10 Januari 2027 [CONFIRMED_BY_SUPERVISOR untuk rentang; tanggal pasti UNKNOWN].

## 2. Judul penelitian terakhir

**Kandidat (STUDENT_DECISION, BELUM DIBEKUKAN):**
> Segmentasi Biner 3D Lubang Jalan Menggunakan Fitur Geometri Lokal pada Point Cloud Kamera Stereo OAK-D Lite

- Frasa "ketidakpastian kedalaman" pernah masuk judul kandidat 18 Des, lalu dikeluarkan (STUDENT_DECISION, 19 Des).
- Judul tidak boleh dibekukan/diubah tanpa keputusan eksplisit mahasiswa; pembekuan judul menunggu pilot (PENDING_DECISION).
- Judul arah lama (≤16 Des, sudah tidak berlaku): estimasi dimensi dan volume lubang memakai OAK-D Lite, dengan frasa "evaluasi akurasi dan analisis sensitivitas parameter".

## 3. Topik awal dari dosen dan saran terverifikasi

Topik awal arah dosen (bahan bimbingan 22 Nov 2026): **estimasi dimensi dan volume lubang jalan dari point cloud OAK-D Lite**, dengan GT pasir kering/validasi cetakan. Status judul saat itu "kerja, bukan disetujui".

Saran/keputusan yang benar-benar kata dosen [CONFIRMED_BY_SUPERVISOR]:
1. Bimbingan 16 Des 2026: research gap arah lama (volume) dinilai kurang kuat; dosen menyarankan **3D segmentation** tanpa deep learning. Acuan: `rancangan_penelitian_3d_segmentation_lubang_jalan.md` (unduhan user).
2. Subbab Bab III 3.1–3.5 disetujui (8 Des 2026, untuk struktur lama).
3. Permintaan pembimbing: pastikan kombinasi relative depth + normal + curvature + roughness + depth uncertainty belum pernah dikembangkan sebelum implementasi.
4. Kedalaman maksimum vs mistar = usulan dosen; hanya diambil jika dosen meminta eksplisit [status: tidak diambil untuk sempro; menunggu].
5. Rentang sempro 6–10 Jan 2027.

Yang BUKAN kata dosen (AI_RECOMMENDATION / STUDENT_DECISION):
- Kerangka v5.2 (Sun dkk. 2025 → perbaikan), 4 kritik mahasiswa 17 Des, proposal GPT dan revisi GPT (v120/v121 diadopsi selektif oleh mahasiswa), pilihan analisis karakteristik kesalahan "Level A" (keputusan mahasiswa 23 Des), rencana volume Opsi 1/2/3, rencana kontingensi DL hybrid, seluruh keputusan 9 kontradiksi GPT vs v120 (mahasiswa, 24 Des).

## 4. Tujuan penelitian dan rumusan masalah (v121, Bab 1)

Rumusan masalah (dua butir):
1. Bagaimana perubahan IoU dan F1 akibat penambahan sudut normal, kelengkungan, dan kekasaran pada model dasar berbasis kedalaman relatif?
2. Bagaimana pengaruh penghilangan satu fitur dari konfigurasi lengkap terhadap IoU dan F1?

Tujuan penelitian (dua butir, sejalan rumusan):
1. Mengukur perubahan IoU dan F1 akibat penambahan sudut normal, kelengkungan, dan kekasaran pada model dasar berbasis kedalaman relatif.
2. Menentukan pengaruh penghilangan satu fitur dari konfigurasi lengkap terhadap IoU dan F1.

Analisis pendukung (bukan rumusan baru): pemeriksaan letak kesalahan label (pita tepi 2 px utama + 4 px sensitivitas) dan perubahan estimasi kedalaman maksimum (H_pred vs H_acuan, pembanding fisik H_fisik jika pilot layak).

## 5. Ruang lingkup / batasan (Subbab 1.5, v121, butir a–k)

a. Objek: lubang jalan aspal kering; lubang berair/terisi material dikeluarkan.
b. OAK-D Lite statis di tripod, menghadap nadir; kemiringan sumbu optik terhadap vertikal < 5° (waterpass); sudut relatif bidang jalan dari regresi bidang dicatat, > 8° hanya peringatan; jarak kerja maksimal 0,7 m; jarak, jumlah frame, dan konfigurasi dibekukan lewat karakterisasi sensor + pilot.
c. Satu bidang referensi per sesi.
d. Segmentasi biner per titik; satu lubang sasaran per sesi; tanpa pemisahan instance otomatis.
e. Label acuan anotasi manual per titik, tidak diturunkan dari ambang kedalaman/keluaran metode.
f. Fokus kontribusi fitur geometri lokal pada regresi logistik; tanpa interaksi antarfitur; tanpa perbandingan model deep learning.
g. Titik tanpa kedalaman valid tidak diimputasi, dikeluarkan dari evaluasi; rasio titik valid dilaporkan.
h. Hasil hanya berlaku pada kondisi pengujian (satu perangkat, aspal kering, tekstur/pencahayaan teramati).
i. Minimal 10 lubang kedalaman awal > 20 mm; target praktis 20–30 lubang; uji pendahuluan 3–5 lubang terpisah; kedalaman > 2 cm = penyaring sampel lapangan, bukan validasi segmentasi.
j. Analisis pendukung: letak kesalahan label + kedalaman maksimum; pembandingan fisik hanya jika prosedur layak di uji pendahuluan; **tidak** mengestimasi panjang, lebar, luas, volume, atau tingkat keparahan.
k. Unit analisis independen = lubang fisik; perbandingan berpasangan per lubang.

## 6. Riwayat perubahan arah penelitian

| Waktu | Peristiwa | Alasan |
|---|---|---|
| ≤22 Nov | Arah awal: estimasi dimensi + volume (GT pasir kering, cetakan; integrasi grid + alpha shape; OBB 2D) | Topik dari dosen |
| 3 Des | Konfigurasi akuisisi dibekukan (`config/acquisition-2026-12-03.json`) | Protokol E2 |
| 8 Des | Struktur 3.1–3.5 lama disetujui dosen | Bimbingan |
| 14–15 Des | E2 dua batch: 3 run sah (0,5/0,7/0,9 m), σ 1 px 2,05/2,71/6,49 mm; jarak kerja ≤ 0,7 m dipilih | σ @0,85 m melebihi t_hole 5 mm |
| 16 Des | [CONFIRMED_BY_SUPERVISOR] dosen: gap arah lama lemah → 3D segmentation | Bimbingan |
| 17 Des | Pivot v5.2: volume, pasir kering, OBB, E1/B0/B1, 6 kelas, Point Transformer/RandLA-Net, gap G1–G5 lama dikeluarkan dari Bab I–III | Keputusan dosen + kritik mahasiswa |
| 18–19 Des | GT pasir kering digugurkan total; fitur final h/θ/κ/R; θ via regresi lokal; jendela 31 px; `sempro-bab1-3-v89` dibuat (v77–v92) | Kajian literatur + uji fitur |
| 20–23 Des | v96–v114: telaah 16 studi (Tabel 2.1/2.2), regresi logistik, nested LOFO, analisis kesalahan, 3.3.10 baru; Level A dipilih pengganti volume | Kritik penguji simulasi + keputusan mahasiswa |
| 23–24 Des | v115–v120: adopsi Proposal GPT + arah kedalaman maksimum (2.10.1/2.10.2, Pers. 2.16, 3.3.10, Gambar 3.8, Tabel 3.1/3.2/3.3 diperluas) | AI_RECOMMENDATION diadopsi selektif mahasiswa |
| 24 Des | v121: adopsi selektif revisi GPT + sinkronisasi naskah↔kode (9 kontradiksi diputuskan mahasiswa) | Sinkronisasi metodologi dengan kode |
| 24 Des | Pilot 11 sesi L01–L14 ITK dianotasi; eksperimen metode dihentikan sementara, fokus akuisisi data | Keputusan mahasiswa |

## 7. Keputusan yang sudah dibekukan (STUDENT_DECISION per 23–24 Des)

- Sensor OAK-D Lite stereo pasif, baseline 75 mm, stereo internal 640×480, depth 1280×720 selaras RGB, f≈982 px, cx≈631, cy≈371.
- Jarak kerja lapangan ≤ 0,7 m (dasar: E2 σ 6,49 mm @0,85 m > t_hole 5 mm).
- Label biner per titik; GT poligon RGB; anotator buta depth (annotate.py RGB-only).
- Empat fitur: h (RANSAC bidang 2-pass), θ (regresi bidang lokal), κ = λ₀/Σλ (κ=0 saat Σλ=0, sesuai kode), R (RMS residu regresi lokal); jendela 31×31 px; minimum 200 titik valid.
- Regresi logistik: L2 α=0,01 tetap, intersep tanpa penalti, ambang 0,5, tanpa bobot kelas; standardisasi mean–SD dari data latih tiap lipatan.
- Varian ablasi A(h) → B(+θ) → C(+κ) → D(+R) + penghilangan satu fitur dari D; baseline geometris RANSAC (h>t_hole, komponen 8-arah terbesar, tie-break argmax).
- Validasi nested leave-one-hole-out per lubang fisik; metrik utama IoU + F1 (makro per lubang), pendamping presisi/recall/AP.
- Pasir kering/validasi cetakan digugurkan total.
- Tanpa klaim temporal fusion/live sebagai kontribusi; klaim gap ter-hedge ("belum ditemukan pada artikel yang ditelaah").
- Untuk sempro: Bab I–III tanpa hasil/pilot/angka eksternal.

## 8. Keputusan masih sementara (PILOT)

- Pilot 11 folder L01–L14 (lihat DATASET-ACQUISITION.md); belum final; H_fisik belum diukur; waterpass belum diukur.
- Prosedur H_fisik 5 posisi × 3 putaran, median nilai terbesar — berlaku "jika pilot layak".
- Pita tepi 2 px utama + 4 px sensitivitas; H_pred dari semua h pada mask (nonpositif = diagnostik).
- RANSAC periferal kandidat utama perbaikan preprocessing (belum diterapkan di kode fitur).
- ROI andal margin kiri 250 px / kanan 200 px (config validity pilot 24 Des, `pilot-sementara`).
- Parameter numerik (31 px, 200 titik, voxel 5 mm, t_hole 5 mm, ambang RANSAC 5 mm) = nilai awal implementasi, bukan hasil pemilihan lipatan dalam.
- ID lubang fisik pilot sementara memakai nomor sesi.

## 9. Keputusan menunggu (PENDING_DECISION)

- Volume (Opsi 1/2/3): menunggu dosen; Opsi 3 tidak disarankan.
- Deep learning / PointNet++ / hybrid (metode B/C): hanya jika dosen minta eksplisit; rencana cadangan C = MLP 4→32→16→1, 5 seed.
- Kedalaman maksimum vs mistar sebagai target: usulan dosen, belum diminta eksplisit; tidak untuk sempro.
- Judul final.
- Tanggal pasti sempro.
- Persetujuan dosen atas RQ/jumlah sampel/kriteria berhasil: UNKNOWN.

## 10. Permasalahan penelitian belum terselesaikan

- Apakah kedalaman relatif tunggal cukup untuk segmentasi pada stereo pasif berderau → dijawab ablasi (belum dijalankan pada data utama).
- Kegagalan bidang RANSAC jatuh ke dasar cekungan pada sesi pilot (L03/L09/L14) → kandidat perbaikan RANSAC periferal.
- Artefak depth di tepi frame (outlier jauh 54–60 m) → margin validitas pilot.
- Registrasi RGB–depth belum terukur (toleransi rencana median ≤2 px, P95 ≤4 px).
- H_fisik belum terukur di lapangan; kelayakan prosedur belum diuji.
- Evaluasi eksploratif kode (nested LOFO, AP, bootstrap, Spearman, analisis tepi, E3 derau, LODO dua arah) belum diimplementasi.

## 11. Alternatif arah yang dipertimbangkan (konteks keputusan terbaru)

Kode A (geometric-based 3D segmentation) dievaluasi ulang; C belum keputusan final:
- **A. Geometric-based 3D segmentation** (inti skripsi): ablasi fitur h/θ/κ/R pada regresi logistik.
  - **A1. Random Forest** sebagai pengujian keterbitasan batas regresi logistik (bukan perbaikan utama); eksperimen dihentikan sementara 24 Des, hanya tahap cache fitur.
  - **A2. Adaptive road surface estimation** sebagai kandidat perbaikan preprocessing (RANSAC periferal).
  - **A3. Uncertainty-aware segmentation** sebagai kandidat kontribusi (hipotesis tambahan, keluar dari judul kandidat).
  - **A4. Boundary refinement** jika didukung karakteristik kesalahan segmentasi (pita tepi).
- **C. Fusi fitur RGB dan geometri**: alternatif jika pendekatan geometris belum memadai; belum keputusan final.
- Jangan menetapkan judul/arah baru tanpa keputusan eksplisit mahasiswa.

## 12. Batasan waktu, perangkat, komputasi

- Waktu: sempro 6–10 Jan 2027; pengumpulan data utama Jan 2027; analisis Jan–Feb; derau/eksternal Feb–Mar; penulisan Mar–Apr (Tabel 3.3 v121).
- Perangkat: OAK-D Lite (stereo pasif, 2× OV7251 mono global shutter 640×480, tanpa IR projector, FOV ~86°/73°/58°, akurasi pabrikan <2% <3 m @480p), tripod, meteran, waterpass, mistar + penggaris mm (pemeriksaan kedalaman lapangan).
- Komputasi: laptop CPU; tanpa GPU untuk penelitian (DL hybrid cadangan MLP ~700 parameter dianggap layak di CPU); RANSAC+SOR+voxel ~1–3 s per frame di Python.

## 13. Status persetujuan dosen (ringkas)

Terverifikasi: saran 3D segmentation (16 Des), persetujuan struktur 3.1–3.5 lama (8 Des), permintaan cek novelty kombinasi fitur, rentang sempro. Sisanya (judul, RQ final, jumlah sampel, kriteria berhasil, volume, DL, pengukuran fisik) UNKNOWN / menunggu. Rekomendasi AI apa pun tidak boleh dilaporkan sebagai persetujuan dosen.
