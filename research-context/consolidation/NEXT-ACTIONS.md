# Tindakan Minimum Berikutnya

Urutan ini adalah rekomendasi, bukan keputusan yang sudah disetujui.

Target administrasi pendaftaran sempro: 6–10 Januari 2027. Prioritas sampai tanggal itu adalah konsistensi proposal dan jawaban metodologi yang dapat dipertanggungjawabkan. Jangan menunggu pipeline eksperimen utama selesai untuk mendaftarkan sempro jika tenggat menuntut versi proposal yang layak dan disetujui pembimbing.

## Sebelum seminar proposal

1. Setujui kontrak A+: M1–M4, empat kontras, metrik IoU/F1 makro per lubang, dan peran RF sebagai eksploratif.
2. Putuskan formulasi regularisasi. Bab III menetapkan α=0,01 tetap, tetapi rumus mean-loss tidak cocok dengan sum-loss kode. Reviewer menyarankan mean-loss dan α=0,01 sebagai kandidat awal; keputusan nilai/formulasi tetap milik mahasiswa/pembimbing.
3. Pertahankan nested leave-one-hole-out yang sudah tertulis di Bab III; perjelas ID lubang fisik, fungsi inner/outer, serta penanganan jumlah lubang terbatas. Proposal menargetkan 20–30 lubang, minimum awal 10, dan satu sesi utama per lubang.
4. Bedakan parameter yang sudah didukung pilot dari kandidat yang belum final: jarak ≤0,7 m, FPS 15, N frame, W31/min200, validity mask, B2, ambang baseline.
5. Nyatakan hasil A1–A3/A2/RFsa sebagai pilot. Fan hanya eksploratif; belum ada hasil dataset utama atau akurasi kedalaman fisik.
6. Tetapkan sejak awal bahwa hasil M1/baseline yang unggul tetap dapat menjawab pertanyaan kontribusi fitur. Jangan menjanjikan peningkatan.

## Sebelum pengumpulan utama

1. Tulis SOP akuisisi: jarak aktual, waterpass, FPS, N frame, settle, permukaan, pencahayaan, urutan, pengulangan dan keputusan penerimaan/penolakan.
2. Lakukan E2 pendahuluan terkontrol pada setup final. Bandingkan N dari stabilitas median/σz, valid ratio dan biaya, bukan IoU test.
3. Catat satu ID permanen per lubang fisik dan relasikan semua sesi. Tentukan aturan pengulangan/pemilihan sesi sebelum melihat skor.
4. Selesaikan pedoman/adjudikasi label dan ukur registrasi RGB–depth. Simpan versi anotasi dan hash tanpa menimpa hasil lama.
5. Bekukan Vdepth/Veval secara label-buta. Kandidat model harus memakai domain evaluasi setara; tetapkan aturan coverage sebelum validasi parameter.
6. Tetapkan B2, RANSAC, dua refit global, orientasi, dukungan bidang, SOR/voxel dan diagnostik gagal bidang. Gunakan uji pendahuluan, bukan skor outer test.
7. Tetapkan kandidat ukuran jendela, minimum tetangga, baseline, jumlah target/minimum lubang dan rencana nested LOHO.
8. Tetapkan unit/cap sampling, stratifikasi, seed dan aturan kelas jarang. Sampel harus sama antarmodel; statistik preprocessing hanya dari data latih.
9. Implementasikan pipeline A+ berversi: σz, M1–M4, nested group validation, metrik/AP, checkpoint, manifest hash dan resume. Pertahankan artefak pilot.
10. Ukur waktu/memori memakai pilot. Jika nested LOHO tidak layak, diskusikan revisi rancangan sebelum data utama.
11. Verifikasi pipeline dengan selftest, kontrol identik, split leakage, confusion dan rekonstruksi skor. Ini verifikasi software, bukan eksperimen pemilihan konfigurasi.

Rancangan Bab III juga menetapkan 3–5 lubang uji pendahuluan di luar sampel utama untuk memeriksa coverage, kestabilan fitur, registrasi dan keterulangan pengukuran. Jangan memasukkan lubang pengembangan atau pilot tersebut ke outer fold utama.

## Sebelum outer fold utama dibuka

- Arsipkan kode/commit, config, versi paket, mapping lubang, hash label, seed, split, domain mask, model dan aturan agregasi.
- Kunci empat kontras, metrik, penanganan missing/empty, bootstrap di unit lubang dan cara melaporkan interval.
- Jangan pilih parameter dari outer test. Catat setiap deviasi sebagai versi protokol baru.

## Setelah eksperimen utama

- Verifikasi hash, split, sampling, confusion dan skor dari prediksi tersimpan.
- Laporkan mean/median empat kontras, jumlah unit naik/seri/turun, coverage, kualitas bidang, batas label dan ketidakpastian.
- Pisahkan `Hpred−Hacuan` dari `Hpred−Hfisik`. Laporkan Hfisik hanya jika prosedur lapangan memadai.
- Bangun Bab IV/V dari artefak aktual; jangan memindahkan angka pilot sebagai hasil utama.

## Persetujuan mahasiswa/pembimbing diperlukan

- Regularisasi; N frame/E2; unit dan batas sampling.
- V/Veval, B2 dan parameter bidang; ukuran jendela dan ambang baseline.
- Jumlah lubang dan kelayakan nested LOHO.
- Peran E3 derau, Hfisik, RF dan GUI sebagai analisis sekunder.
