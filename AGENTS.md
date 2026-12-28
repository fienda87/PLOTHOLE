# Kontrak agent skripsi

## Sumber dan cakupan

- Penelitian ini adalah segmentasi biner lubang jalan per titik dari point cloud OAK-D Lite. Ablasi fitur geometri lokal dan variasi temporal dinilai dengan IoU/F1 per lubang fisik.
- Keputusan penelitian mengikuti instruksi terbaru mahasiswa, lalu `C:\Users\acerr\Documents\fienda\Notes\tugas-akhir\konteks-skripsi-v6.md` dan `outline-skripsi-v6.md`. Baca `C:\Users\acerr\Documents\fienda\Index.md` sebelum kerja bermakna.
- `thesis/manuscript/` adalah salinan modular Bab I–III dari Google Doc pada revisi yang tercatat di `thesis/manuscript/SOURCE.md`. Google Doc tetap terpisah; tidak ada sinkronisasi otomatis dua arah.
- `research-context/CURRENT-STATE.md` menjelaskan status historis. Kode dan konfigurasi adalah bukti implementasi aktual; laporan serta manifest run adalah bukti hasil. Jika bertentangan, laporkan konflik sebelum membuat klaim.

## Peta kontrak

| Area | Kontrak | Fungsi |
| --- | --- | --- |
| `thesis/` | [thesis/AGENTS.md](thesis/AGENTS.md) | Naskah modular, indeks, aset, dan bukti |
| `guide/` | [guide/AGENTS.md](guide/AGENTS.md) | Panduan ITK skema skripsi dan gaya lokal |
| `reference/` | [reference/AGENTS.md](reference/AGENTS.md) | Pustaka dan asal klaim ilmiah |
| `.agents/` | [.agents/AGENTS.md](.agents/AGENTS.md) | Aturan serta skill operasional |

## Alur revisi

1. Baca kontrak akar, kontrak area tujuan, [daftar isi](thesis/manuscript/DAFTAR_ISI.md), lalu file subbab yang terkait.
2. Ubah file subbab pemilik isi. File `BAB_1.md`–`BAB_3.md` dan `DAFTAR_ISI.md` adalah indeks; perbarui bila judul atau urutan berubah.
3. Periksa aturan penulisan, sitasi, tabel, gambar, dan status bukti di `.agents/rules/`.
4. Jalankan verifikator naskah untuk perubahan naskah. Laporkan hasil dan keterbatasannya.

## Batas kerja

- Jangan mengarang sitasi, DOI, angka, persetujuan dosen, atau hasil. Angka pilot tidak masuk Bab I–III sebagai hasil final.
- Jangan mengedit Google Doc atau DOCX tanpa izin eksplisit. Jangan menimpa data mentah, anotasi asli, hasil eksperimen lama, atau cache bersama.
- Sebelum kerja paralel, tetapkan pemilik file dan direktori output per agent. Gunakan folder run unik; satu agent saja menulis indeks atau daftar pustaka pada satu waktu.
- Pertahankan perubahan Git yang ada. Jangan stage, commit, reset, atau push tanpa instruksi langsung.

Rancangan navigasi terinspirasi oleh [repo TA NotHydra](https://github.com/NotHydra/uhf-rfid-part-localization-thesis); aturan penelitian di sini mengikuti skripsi Risky Alfienda.
