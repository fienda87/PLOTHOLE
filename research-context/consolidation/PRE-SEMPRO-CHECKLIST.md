# Checklist Pra-Sempro — Target 6–10 Januari 2027

Tujuan sprint ini adalah proposal konsisten dan jawaban metodologi siap dibahas. Pipeline utama serta seluruh parameter lapangan tidak harus selesai sebelum pendaftaran bila jadwal tidak memungkinkan; keputusan yang belum final harus ditandai sebagai prosedur penetapan, bukan angka hasil.

## Lima tindakan paling mendesak

1. **Benahi persamaan regresi logistik.** Proposal memakai mean-loss α=0,01; kode memakai sum-loss λ=0,01. Jelaskan rekomendasi mean-loss, gradient/Hessian dibagi n, dan intersep tetap tanpa penalti. Minta keputusan pembimbing sebelum mengubah source.
2. **Kunci crosswalk A+.** Tulis M1=h, M2=h+θ+κ+R, M3=h+σz, M4=semua; baseline terpisah. Tegaskan A2 punya penamaan berbeda dan A2 M1 adalah baseline.
3. **Benahi penjelasan L04.** LR M3/H1 = IoU 80,92%, recall 81,54%; RF M3 sqrt =17,21%/18,20%; RF all=16,03%/17,17%. Penambahan σz merugikan kedua LR/RF di L04, lebih ekstrem pada RF, tanpa klaim kausal.
4. **Pertahankan nested LOHO dan unit fisik.** Satu sesi utama per lubang, seluruh sesi satu lubang tetap dalam grup. Target proposal 20–30; minimum awal 10. Jelaskan pengembangan 11 sesi dan pretest 3–5 lubang berada di luar sampel utama.
5. **Tampilkan register parameter.** Pisahkan yang sudah ditulis (15fps, 0,7m, B2, 31/200, α=.01, threshold .5) dari nilai yang masih harus ditentukan (N frame, validity mask, sampling cap dan kandidat inner). Jangan klaim angka yang belum diuji.

## Pemeriksaan berkas sebelum dikirim ke pembimbing

- [ ] RQ, tujuan, faktor, tanda kontras dan tabel model konsisten pada Bab I–III.
- [ ] Nama M1–M4 tidak tertukar dengan A2 M1–M3, A1 E1–E5, A1.3 A–D, atau A3 H0/H1/D0/D1.
- [ ] Baseline B terpisah dari M1–M4; RF dan Fan disebut eksploratif.
- [ ] IoU makro per lubang diposisikan primer sesuai persetujuan; F1/precision/recall/AP pendamping.
- [ ] AP hanya dilaporkan untuk prediksi probabilistik; aturan empty/undefined jelas.
- [ ] Nested LOHO benar-benar dikelompokkan menurut lubang fisik; data pilot/pretest dikeluarkan dari main.
- [ ] Domain Veval sama antarmodel, coverage dilaporkan, statistik standardisasi/imputasi fold-local.
- [ ] Ambang LR primer p≥0,5; threshold diagnostics dibedakan dari konfigurasi primer.
- [ ] α regulerisasi tidak dicampur dengan α penyesuaian G2 A3.
- [ ] Drift menjelaskan beda proposal dan `capture.py`; sudut waterpass dipisah dari tilt bidang.
- [ ] B2, dua refit 5mm, SOR k20/std2, voxel 2/5mm inner tercermin konsisten.
- [ ] Registrasi RGB–depth punya toleransi proposal median≤2px/P95≤4px dan rencana ukur; pilot belum memenuhi pengukuran tersebut.
- [ ] Hfisik bersyarat pada uji keterulangan; tidak mengklaim akurasi fisik dari Hpred−Hacuan.
- [ ] E3 derau hanya sekunder untuk M1/M2; volume, Fan, RF tidak menjadi eksperimen utama.
- [ ] Semua angka pilot diberi label pilot dan bersumber; tidak dipindahkan sebagai hasil utama.

## Jawaban lisan yang perlu siap

1. Mengapa disebut segmentasi 3D per titik bila label berasal dari RGB?
2. Mengapa tiap lubang fisik harus ditahan utuh di outer/inner split?
3. Apa beda h, θ/κ/R dan σz; dari sumber data mana tiap fitur berasal?
4. Bagaimana nested LOHO mencegah pilihan parameter melihat lubang uji?
5. Mengapa pilot belum membuktikan fitur tambahan meningkatkan performa?
6. Bagaimana interpretasi jika baseline/M1 terbaik atau hasil selisih mendekati nol?
7. Apa mismatch regularisasi proposal dengan `segment.py`, serta apa rencana revisinya?
8. Mengapa A2 menunjukkan bidang penting tetapi C/P3 tidak otomatis menjadi metode final?
9. Apa makna anomali L04 dan mengapa hubungan σz–kegagalan tidak dianggap kausal?
10. Bagaimana anotasi, registrasi dan pengukuran Hfisik dipisahkan dari evaluasi model?

## Sesudah pendaftaran / sebelum data utama

- Minta persetujuan parameter pada `PARAMETER-DECISION-REGISTER.md`.
- Selesaikan E2 terkontrol, mapping ID fisik, validasi registrasi, pedoman anotasi, common domain, pipeline dan uji kebocoran.
- Jangan mulai eksperimen utama sampai config, split, regularisasi, sampling dan acceptance criteria memiliki versi/hash yang disepakati.
