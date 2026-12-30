# Kontrak A+ dibanding bukti A3

## Konsep yang dipertahankan

- Label per titik pada domain evaluasi bersama per sesi.
- Kedalaman relatif `h` dan geometri lokal sebagai fitur segmentasi.
- σz sebagai fitur temporal tambahan; dihitung dengan simpangan baku populasi (`ddof=0`) dan dukungan `max(3, ceil(T/2))`.
- Baseline geometris `h > t_hole`, komponen terbesar delapan arah, isi rongga, lalu evaluasi pada Veval.
- Standardisasi/imputasi statistik training-only, nested grouped validation, dan kontras berpasangan.

## Bukan eksperimen yang sama

| Aspek | Artefak A3 lama | Kontrak A+ saat ini |
|---|---|---|
| Unit split | Sesi (data pilot) | Lubang fisik terverifikasi untuk studi utama; sesi-proksi terpisah untuk diagnostik pilot |
| Model | Beberapa konfigurasi A3 dan audit LR/RF | M1=h; M2=h+θ+κ+R; M3=h+σz; M4=h+θ+κ+R+σz |
| Pemetaan A3 yang dipakai sebagai nama saja | H0, D0, H1, D1 pada urutan run A3 yang dicatat | H0→M1, D0→M2, H1→M3, D1→M4; hasil tetap tidak boleh digabung sebagai uji A+ |
| Regularisasi | Prototipe tertentu memakai sum-loss + penalti 0.01 | Mean log-loss + (α/2)||w||², α=0.01; solver dibagi n aktual |
| T/σz | Stack A3 aktual 27 atau 30 bingkai | Pilot mempertahankan T aktual; utama menunggu E2 |
| Parameter spasial | Konfigurasi lama termasuk jendela/window tertentu | 18 kombinasi window 21/31/41 × voxel 2/5 mm × inlier 3/5/7 mm |
| Identitas objek | Sesi lama tidak memberi bukti ID fisik lintas sesi | Tidak mengklaim LOHO fisik untuk pilot |
| Model tambahan | RF pernah dieksplorasi | RF bukan model utama A+ |

## Yang dapat ditarik dari audit A3

- `audit.csv`, `run_config.json`, dan header NPY memberi metadata jumlah frame dan beberapa lokasi input.
- L01 dan L02 memiliki 30 frame; L03, L04, L06, L08, L09, L10, L12, L13, dan L14 masing-masing memiliki 27 menurut audit.
- Crosswalk path menunjukkan sebagian sesi di `pilot data/<session>`, sementara L09/L13 memiliki lokasi direktori berbeda. Template manifest sudah mencerminkan jalur yang tercatat.
- L10 dan L12 adalah dua lubang fisik berbeda berdasarkan konfirmasi mahasiswa; GROUP-8 tetap skenario sensitivitas konservatif jika disebut di laporan audit lain.

## Tidak bisa dipulihkan atau diverifikasi dari hasil A3

- Label lama/cache hasil tidak menggantikan stack asli untuk menghitung ulang median/σz dan 18 konfigurasi fitur.
- Sesi-proksi tidak menetapkan identitas fisik semua objek atau pembagian LOHO utama.
- Header dan resolusi tidak membuktikan registrasi RGB-depth atau kualitas anotasi.
- Hasil RF, sensitivitas tanpa L04, dan pelatihan ulang dengan `max_features=1.0` adalah analisis A3 yang berbeda. Performa RF tersebut tidak otomatis menjawab kontribusi σz pada konfigurasi LR A+.
- Perubahan L04 dan penurunan recall tidak membuktikan hubungan sebab-akibat antara drift σz dan kegagalan segmentasi.
- Tidak ada data A3 yang dipaketkan, dibaca sebagai payload, atau diproses ulang oleh pipeline saat pembuatan paket ini.

## Sumber input paket baru

Pipeline memerlukan `depth_frames.npy`, `K.npy`, `labels_gt.npy`, dan `meta.json`. `depth_median.npy` tidak wajib karena median dihitung dari stack; cache satu jendela tidak cukup untuk pencarian kandidat. Lihat `CLOUD-INPUTS.md` untuk kontrak input dan batas verifikasinya.
