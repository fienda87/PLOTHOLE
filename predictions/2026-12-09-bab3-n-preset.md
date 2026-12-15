# Pra-registrasi Bab III — jumlah frame N dan preset depth

Status: **belum dijalankan**. Berkas ini ditulis sebelum E2.
Commit rujukan: `[isi setelah commit]`
Tanggal ditulis: 2026-12-09

Tujuan: dua pertanyaan terbuka di `config/acquisition-2026-12-03.json`
(`open_questions`) dijawab dengan aturan tetap, bukan dengan taksiran.
Aturan tidak boleh diubah setelah data E2 terlihat.

## D1 — Jumlah frame median `N`

Kandidat: 1, 5, 15, 30.

Prosedur:
1. Kamera diam pada jarak 0,7 / 0,85 / 1,0 m, target bidang datar berjarak diketahui.
2. Rekam 30 frame per jarak, tanpa filter on-device.
3. Hitung median running `N` frame dan galat baku median untuk tiap kandidat.

Aturan pilih: `N` terkecil yang memenuhi dua syarat pada ketiga jarak.
- |median(N) − median(30)| ≤ 5% dari median(30).
- galat baku median ≤ 0,5 mm.

Jika tidak ada yang memenuhi, `N = 30` dan dicatat sebagai batas metode.
Nilai 5% dan 0,5 mm adalah **usulan**; perubahan harus dicatat di sini sebelum E2.

Konsekuensi pada naskah: 3.3.2 memuat angka `N` hanya setelah aturan ini dijalankan.

## D2 — Preset depth

Kandidat: DEFAULT, HIGH_DENSITY, HIGH_ACCURACY.

Prosedur:
1. Tiga preset × tiga jarak × 30 frame pada bidang datar berjarak diketahui.
2. Hitung `valid_ratio`, bias, dan simpangan baku berulang per sel.

Aturan pilih:
- `valid_ratio ≥ 0,9` pada ketiga jarak, dan |bias| ≤ 0,5 mm.
- Jika lebih dari satu lolos, pilih simpangan baku terkecil.
- Jika tidak ada yang lolos, preset DEFAULT dan dicatat sebagai keterbatasan.

## Dasar penetapan ambang

Ambang tidak diambil dari hasil E2. Ambang ditetapkan lebih dulu dari anggaran galat
dan ketidakpastian *ground truth*. Nilai di bawah adalah keputusan desain.

### Ambang 5% untuk jumlah frame

Total anggaran galat volume pada tingkat klaim A adalah 15% (median |error|).
Anggaran dibagi ke tiga sumber galat: akuisisi, bidang/segmentasi, dan
*ground truth*. Setiap sumber memperoleh sepertiga, yaitu 5%.
Uji konvergensi `N` hanya boleh menyumbang galat di bawah jatah akuisisi.
Konsekuensi: ambang 5% bukan angka bulat sembarang, melainkan turunan 15%/3.

### Ambang 0,5 mm untuk bias preset

Kedalaman rata-rata acuan `h̄` ditetapkan 20 mm. Angka 0,5 mm setara 2,5% dari `h̄`.
Ketidakpastian *ground truth* pasir ditargetkan 5% (CV validasi cetakan).
Bias akuisisi dijaga di bawah separuh ketidakpastian itu, yaitu 2,5%.
Konsekuensi: bias kamera tidak mendominasi perbandingan pada Bab IV.

### Ambang 0,9 untuk rasio sel valid

Rasio 0,9 berarti sembilan dari sepuluh piksel pada area lubang memiliki kedalaman valid.
Sisa 10% ditangani aturan sel kosong R2 dan dilaporkan sebagai *coverage*.
Ambang ini menjaga volume tidak bergantung pada interpolasi lebih dari sepersepuluh area.

### Batas kejujuran

Ketiga ambang adalah keputusan, bukan pengukuran. Kalimat di Bab III harus menyebut
dasar pembagiannya. Jika penguji menolak anggaran 15% atau `h̄` 20 mm, ambang ikut berubah.
Angka tidak boleh disesuaikan setelah hasil E4 terlihat.

## Yang tidak dipra-registrasi di sini

- `σ_eff`, `t_hole` final, `B_field` — diturunkan dari E2, dipakai di E4.
- Ambang tingkat klaim A/B/C — dibekukan setelah E2, sebelum E4.

## Kriteria falsifikasi

Aturan D1 gagal jika tidak ada `N` yang memenuhi syarat; hasilnya dilaporkan
sebagai batas metode, bukan disesuaikan diam-diam.
Aturan D2 gagal jika tidak ada preset yang lolos; konsekuensinya ditulis di Bab IV.

## Berkas keluaran

- `data/e2_n_frames.json`
- `data/e2_preset.json`
- `predictions/` catatan tanggal run + commit


## Adendum 2026-12-09 (setelah review)

- E3 dipecah: E3a sintetis untuk c, voxel, t_hole, aturan sel kosong; E3b frame tersimpan untuk tau dan lebar cincin.
- Seed 30 adalah seed RANSAC, bukan derau sensor.
- Anggaran galat total 20% (GT 7%, geometri 7%, agregasi 6%).
- Jumlah konfigurasi dan total run dibekukan setelah E2 menentukan level t_hole.
