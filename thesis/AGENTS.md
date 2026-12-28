# Kontrak naskah

- `manuscript/DAFTAR_ISI.md` adalah indeks utama; `BAB_1.md`–`BAB_3.md` memuat pengantar dan tautan subbab.
- `DAFTAR_GAMBAR.md`, `DAFTAR_TABEL.md`, dan `DAFTAR_NOTASI.md` mengindeks aset serta simbol. Perbarui daftar yang terdampak saat caption atau notasi berubah.
- Satu file `X.Y_*.md` atau `X.Y.Z_*.md` memuat satu unit revisi. File induk subbab beranak hanya memuat pengantarnya.
- Untuk revisi, baca file tujuan, induk bab, aturan terkait, lalu pustaka atau bukti yang mendukung klaim. Perbarui indeks hanya jika judul atau urutan berubah.
- Gambar berada di `assets/images/`; tautan relatif dari file naskah adalah `../assets/images/`. Jangan mengubah aset hasil ekspor tanpa mencatat sumber baru.
- `manuscript/SOURCE.md` mencatat revisi Google Doc dan batas ekspor. Bab IV–V pada sumber masih contoh template sehingga belum menjadi modul penelitian.
- Daftar pustaka pada sumber masih contoh template. Gunakan pustaka yang diverifikasi dan jangan mengisi daftar pustaka dengan contoh template.
- Naskah modular tidak otomatis menggantikan Google Doc. Jangan mengedit Google Doc atau DOCX tanpa izin eksplisit.
- Jalankan `python .agents/skills/manuscript-drafting-ops/scripts/verify_manuscript.py` setelah revisi yang menyentuh naskah.
