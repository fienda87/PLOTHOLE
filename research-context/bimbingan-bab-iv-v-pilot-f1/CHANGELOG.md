# Changelog

## 2026-12-31 — Penyelarasan modul dengan pilot A+ r4.3

- Mengganti angka A3 yang tersisa dengan hasil run r4.3 `itk_r43_full01` pada modul Bab IV–V.
- Memperbaiki empat kontras IoU/F1, cakupan anotasi, baseline, dan contoh confusion counts.
- Menghapus narasi kedalaman A2 dari modul Bab IV–V; 4.5 kini membahas batas h M1 dan tingkat galat wilayah.
- Menempatkan L09 dalam satu paragraf keterbatasan Bab IV dan mempertahankannya di tabel serta perhitungan.
- Menyelaraskan nomor Gambar 4.1–4.8 dengan aset pilot sumber.
- Menandai naskah terakit lama sebagai belum diperbarui; tidak menjalankan kompilasi, eksperimen, atau perubahan kode.

## 2026-12-29 — Penyelarasan format Bab III–V

- Menyamakan indentasi paragraf utama Bab III–V dengan template skripsi ITK.
- Menata heading Bab IV–V, memisahkan judul Bab V, dan memulai Bab V pada halaman baru.
- Mengubah kalimat pengantar tabel Bab IV menjadi caption formal; caption memakai rata tengah dan spasi tunggal.
- Menata ulang delapan tabel Bab IV dengan teks rapat dan garis horizontal agar mendekati tabel Bab III/template.
- TOC, daftar gambar, daftar tabel, dan nomor halaman menunggu finalisasi setelah layout stabil.

## 2026-12-29 — Koreksi nomor halaman indeks

- Mengganti nomor halaman pada daftar isi, daftar gambar, dan daftar tabel agar mengikuti nomor cetak di footer, bukan urutan fisik halaman PDF.
- Memeriksa ulang halaman Bab IV–V dan lampiran pada PDF ekspor; grafik Gambar 4.1 tampil utuh bersama tabel F1.

## 2026-12-28 — Integrasi dan pemeriksaan dokumen induk

- Memasukkan Bab IV–V lengkap ke Google Docs induk dengan tabel native dan grafik ΔIoU tertanam.
- Menambahkan hierarki metrik, satuan n sesi, definisi Δ_mask, serta rencana pengukuran H_fisik pada 3–5 lubang.
- Menyelaraskan daftar isi, daftar gambar, dan daftar tabel dengan halaman hasil ekspor PDF.
- Menandai konflik target sampel dan E3 antara keputusan terbaru dengan Bab I–III live untuk penyelarasan pemiliknya.
- Memperbarui status handoff Google Docs.

## 2026-12-28 — Clarifikasi jawaban RQ1

- Bab IV menyebut M2−M1 dan M4−M3 menambahkan θ, κ, dan R sebagai satu kelompok, sehingga hasil tidak mengisolasi kontribusi tiap fitur.
- Bab V membatasi kesimpulan RQ1 pada perubahan kinerja kelompok geometri.
- Kalimat yang sama diperbarui pada Google Docs pendamping.

## Revisi F1

- Menyalin paket modular v2 tanpa mengubah versi sumber.
- Menghitung ulang F1 dan IoU berpasangan dari CSV run A3 yang hash-nya cocok dengan arsip eksperimen.
- Menambahkan tabel ringkasan F1 dan ΔF1 per sesi untuk empat kontras utama.
- Memperjelas prediksi kosong dan presisi tidak terdefinisi pada L09.
- Menyelaraskan kesimpulan sementara Bab V dengan IoU dan F1.
- Menambahkan skrip hitung CSV-only, dua naskah terakit, dan paket bukti.
- Tidak menjalankan training, inferensi, ekstraksi fitur, atau eksperimen baru.

## Penegasan batas interpretasi

- Menegaskan bahwa θ, κ, dan R diuji sebagai satu kelompok sehingga efek individual tiap fitur tidak dapat disimpulkan.
