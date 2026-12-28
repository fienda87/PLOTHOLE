---
name: manuscript-drafting-ops
description: Revisi naskah modular Bab I–III, sinkronisasi indeks, dan verifikasi integritas naskah skripsi lubang jalan.
---

# Operasi naskah modular

1. Baca `AGENTS.md`, `thesis/AGENTS.md`, `guide/AGENTS.md`, dan aturan `.agents/rules/` yang relevan.
2. Temukan bagian dari `thesis/manuscript/DAFTAR_ISI.md` dan `BAB_N.md`.
3. Edit hanya file `X.Y_*.md` atau `X.Y.Z_*.md` pemilik isi. Sinkronkan indeks bila judul berubah.
4. Periksa sitasi, persamaan, gambar, dan tabel yang terdampak.
5. Jalankan `python .agents/skills/manuscript-drafting-ops/scripts/verify_manuscript.py` dan laporkan temuan.

`import_export.py` hanya untuk impor awal dari ekspor Markdown Google Docs. Skrip menolak menimpa file yang sudah ada.
`build_lists.py` membangkitkan daftar gambar dan tabel dari keterangan pada modul naskah.
