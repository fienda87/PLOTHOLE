---
name: citation-ops
description: Kurasi sumber, metadata halaman, dan sinkronisasi sitasi skripsi.
---

# Operasi sitasi

Baca `reference/AGENTS.md` dan `reference/citation/AGENTS.md`. Periksa sumber asli sebelum membuat metadata. Simpan kunci sitasi, penulis, tahun, judul, DOI/URL, halaman/bagian, dan status verifikasi. Sinkronkan daftar pustaka dengan sitasi pada modul naskah. Jangan menganggap entri RIS sebagai bukti isi artikel.

`scripts/import_ris.py` mengarsipkan metadata RIS dan PDF lokal tanpa mengubah status verifikasi isi. `python -B reference/verify_references.py` memeriksa hash arsip dan melaporkan metadata yang belum ditinjau sebagai PENDING. `python -B .agents/skills/manuscript-drafting-ops/scripts/verify_manuscript.py` memeriksa paritas kunci penulis-tahun saat daftar pustaka final tersedia. Jangan mengubah status menjadi terverifikasi hanya karena hash cocok.
