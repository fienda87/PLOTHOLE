# Pustaka ilmiah

- `source/refs-terpakai.ris`: katalog bibliografi kerja yang sudah ada pada komputer pengguna.
- `citation/INDEX.md`: 20 metadata RIS dan 20 PDF arsip lokal. Isi artikel belum diverifikasi.
- `thesis/manuscript/DAFTAR_PUSTAKA.md`: daftar pustaka naskah; statusnya belum tersinkron karena Google Doc sumber masih berisi contoh template.

Alur: pilih sumber yang benar-benar disitasi, periksa dokumen asli, catat halaman/DOI, lalu sinkronkan daftar pustaka. Pemeriksa naskah melaporkan paritas sitasi sebagai tertunda selama daftar pustaka belum lengkap.

Jalankan `python -B reference/verify_references.py` untuk memeriksa hash PDF arsip dan status tinjauan metadata. Kode keluar 2 berarti berkas terjaga tetapi metadata/sumber masih perlu dicocokkan dengan PDF asli.
