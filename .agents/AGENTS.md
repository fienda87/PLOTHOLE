# Operasi agent lokal

- Kontrak utama berada di [AGENTS.md](../AGENTS.md). Baca kontrak area sebelum mengubah naskah, panduan, atau pustaka.
- `rules/` membagi aturan menurut jenis perubahan. Baca aturan yang sesuai, tanpa memuat seluruh aturan untuk pekerjaan kecil.
- `skills/manuscript-drafting-ops/` mengatur revisi modul dan verifikasinya.
- `skills/citation-ops/` mengatur sumber pustaka dan pencocokan sitasi.
- `thesis/evidence/` menyimpan indeks paket bukti eksperimen; verifikasi integritas dengan `python -B thesis/evidence/verify_evidence.py`.
- `skills/thesis-submission-build/` menjelaskan batas pengemasan dokumen; belum ada build final otomatis.
- Kode verifikasi hanya membaca naskah dan aset. Ia tidak menjalankan eksperimen atau mengubah Google Doc.
