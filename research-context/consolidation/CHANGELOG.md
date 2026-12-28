# Changelog Konsolidasi

## 2026-12-28 — Audit silang dan persiapan kontrak A+

- Memeriksa ulang enam dokumen konsolidasi terhadap laporan, konfigurasi, CSV/JSON, kode terkait, dan proposal modular Bab II–III.
- Memperbaiki atribusi L04: IoU 17,21%/recall 18,20% adalah RF M3 sqrt; LR M3/H1 memperoleh 80,92%/81,54% pada OLD→OLD ITK9-LOSO.
- Menambahkan pembanding LR M1/H0 dan RF M1, serta membatasi interpretasi L04 pada asosiasi observasional tanpa klaim sebab-akibat.
- Menambahkan crosswalk eksplisit A+, A1, A1.3, A2, A3, dan RF A+; indeks M1–M3 A2 tidak disamakan dengan indeks A+.
- Memperjelas A2: P1−P0 untuk A2-M1 memberi mean +13,817 pp dan median +1,928 pp; peningkatan terkonsentrasi pada L03/L14; C robust planar unggul pada skor pilot tetapi tidak ditetapkan sebagai metode final.
- Memisahkan sensitivitas agregasi tanpa L04 dari pelatihan ulang tanpa L04; GROUP-8 dicatat sebagai skenario sensitivitas karena L10 dan L12 adalah lubang fisik berbeda.
- Membuat usulan kontrak konseptual A+, register parameter, rencana implementasi, dan checklist pra-seminar.
- Memperinci perbedaan objective regularisasi proposal dan `segment.py::fit_logistic`; hanya menyusun rekomendasi, tanpa mengubah persamaan atau kode.
- Menandai perbedaan definisi drift proposal dan kode sebagai isu terbuka.
- Menjaga `CURRENT-STATE.md`, Bab I–III, source code, data, cache, dan artefak eksperimen lama tetap tidak berubah oleh pekerjaan ini.
- Tidak menjalankan eksperimen, training, inferensi, ekstraksi fitur, regenerasi cache, atau tes kode.

## Berkas keluaran

Dokumen konsolidasi mencakup enam berkas lama (`EXPERIMENT-INVENTORY.md`, `EVIDENCE-SYNTHESIS.md`, `METHODOLOGY-FREEZE-MATRIX.md`, `IMPLEMENTATION-GAP-AUDIT.md`, `NEXT-ACTIONS.md`, `CURRENT-STATE-PROPOSED.md`) dan enam tambahan (`CONSOLIDATION-CORRECTIONS.md`, `A-PLUS-METHODOLOGY-CONTRACT.md`, `PARAMETER-DECISION-REGISTER.md`, `A-PLUS-IMPLEMENTATION-PLAN.md`, `PRE-SEMPRO-CHECKLIST.md`, dan dokumen ini).
