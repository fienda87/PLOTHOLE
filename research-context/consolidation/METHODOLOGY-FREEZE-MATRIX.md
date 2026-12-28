# Matriks Pembekuan Metodologi

Status berikut adalah usulan untuk dibahas, bukan keputusan final mahasiswa/pembimbing.

Kontrak konseptual M1–M4, empat kontras, metrik, split, dan prinsip fold-safe dirangkum pada `A-PLUS-METHODOLOGY-CONTRACT.md`. Matriks ini menilai status tiap komponen; parameter numeriknya dicatat pada `PARAMETER-DECISION-REGISTER.md`. Crosswalk nama eksperimen tersedia pada `CONSOLIDATION-CORRECTIONS.md`.

- **FREEZE**: definisi dapat dijadikan kontrak eksperimen setelah disetujui.
- **PRETEST**: perlu uji pendahuluan atau keputusan protokol.
- **IMPLEMENTATION**: konsep jelas, kode belum mendukung/selaras.
- **EXPLORATORY**: diagnostik internal, bukan analisis primer.
- **OUT OF SCOPE**: tidak diperlukan dalam eksperimen utama menurut rancangan saat ini.

| Komponen | Status | Bukti pendukung | Keterbatasan | Keputusan yang disarankan | Tindakan berikutnya |
|---|---|---|---|---|---|
| Arah skripsi: segmentasi biner 3D per titik OAK-D Lite | FREEZE | CURRENT-STATE, bab modular, A1–A3. | Pilot belum data utama. | Pertahankan A+; jangan pindah ke volume/RF tanpa persetujuan. | Setujui redaksi RQ dan unit klaim. |
| Faktor A+ M1–M4 | FREEZE | A3 dan RF A+: M1=h; M2=h+θ+κ+R; M3=h+σz; M4=semua. | Kode produksi masih A–D tanpa σz. | Kunci empat definisi dan kontras. | Buat crosswalk di config utama. |
| RQ1/RQ2 dan empat kontras | FREEZE | Hasil A3/rfsa melaporkan M2−M1, M4−M3, M3−M1, M4−M2. | Pilot campuran, tidak menjamin arah data utama. | Pertahankan kontras berpasangan. | Tetapkan mana primer dan aturan estimasi/CI. |
| Regresi logistik primer | FREEZE konseptual | A1/A3 kontrol tervalidasi; LR tetap primer di RF A+. | Regularisasi berbeda dari persamaan proposal. | LR sebagai model primer; RF bukan pengganti. | Putuskan objective α/λ dahulu. |
| Geometri h, θ, κ, R | FREEZE definisi; PRETEST parameter | A1/A2/A3/A1.3 memakai fitur tersebut; h dominan pada A1.3. | Efek fitur kecil/tidak konsisten; bergantung bidang dan jendela. | Pertahankan definisi, hindari klaim keunggulan. | Verifikasi formula, satuan dan kandidat window. |
| σz | FREEZE definisi; PRETEST protokol | A3/rfsa: ddof=0, positif finite, support `max(3,ceil(T/2))`. | L04 shift; σz tinggi juga di non-pothole. | Fitur kandidat dan diagnostik kualitas, bukan gate buang sesi. | Bekukan stack/registrasi/support sebelum utama. |
| Metrik utama | FREEZE | A1/A3 punya IoU/F1 per sesi; tujuan segmentasi per objek. | Pilot session bukan unit fisik terverifikasi. | IoU dan F1 makro per lubang. | Kunci aturan skor empty/undefined dan agregasi. |
| Precision, recall, AP | FREEZE pendamping | Probabilitas OOF tersedia di A1.3/A3/rfsa. | AP tidak berlaku bagi baseline biner; piksel bukan unit CI. | Laporkan sebagai metrik sekunder; AP probabilistik saja. | Seragamkan penanganan nilai undefined. |
| Split per lubang fisik | FREEZE prinsip | Audit ITK-9 menegaskan sesi dan objek bisa berbeda; GROUP-8 hanya sensitivitas. | Mapping pilot lama belum lengkap; data utama belum ada. | Semua rekaman satu lubang harus berada di satu grup. | Catat ID permanen saat akuisisi. |
| Nested leave-one-hole-out | IMPLEMENTATION | Rancangan proposal; A3 hanya outer LOSO sesi. | Belum ada implementasi outer/inner per lubang fisik. | Pertahankan rancangan jika N dan komputasi layak. | Implementasi dan verifikasi leakage sebelum utama. |
| Target/minimum lubang fisik | PRETEST | Draf menyebut target 20–30/minimum 10; pilot 11 sesi. | N efektif dan pengulangan belum dipastikan; belum ada hitung final. | Jangan memakai pilot sebagai justifikasi performa/power. | Tinjau kelayakan, target dan batas klaim bersama pembimbing. |
| Jarak kerja | PRETEST; ≤0,7 m kandidat | E2 σ=2,71mm @0,70m, 6,49mm @0,85m; pilot sekitar 0,7m. | E2 terbatas permukaan datar dan setup tertentu. | Pakai batas sebagai kandidat protokol, bukan akurasi universal. | Uji ulang pada setup final dan catat jarak aktual. |
| FPS dan jumlah frame | FPS 15 kandidat FREEZE; N PRETEST | Config 15 fps; pilot 27–30 frame; pra-registrasi N belum dijalankan. | N menentukan dukungan σz dan stabilitas median. | Pertahankan FPS sementara; pilih N dari kualitas pengukuran/biaya. | SOP E2 bandingkan kandidat N tanpa skor outer. |
| E2 | PRETEST | Batch sah 14 Des; beberapa sesi lain invalid/tanpa status. | Jumlah ulangan, jarak, objek dan gate final belum lengkap. | Definisikan bidang datar, N, pengulangan, σz, drift dan valid ratio. | Tulis protokol sebelum akuisisi E2 ulang. |
| Drift | PRETEST | `capture.py`: median pusat frame akhir−awal; reject jika `abs(drift)>max(3σ,5mm)`. | Endpoint bisa melewatkan gerak tengah; definisi σ harus jelas. | Rumus kandidat, bukan jaminan stabilitas penuh. | Evaluasi gerak terkontrol dan logging ulang. |
| Kemiringan kamera | PRETEST/IMPLEMENTATION | Proposal <5° waterpass; kode warning bidang >8°. | Sudut hasil fit bidang mencampur kamera dan jalan. | Pisahkan pengukuran mekanis dari kemiringan permukaan. | Catat waterpass; jangan pakai tilt plane sebagai substitusi. |
| Vdepth dan Veval | PRETEST | Config pilot margin kiri250/kanan200, band z −0,20/+0,15m; mask sama dalam A1/A3. | Config pilot; coverage GT bervariasi dan ada objek terpotong. | Tetapkan V label-buta dan eval domain sama untuk semua kandidat. | Uji coverage; kunci config/hash sebelum utama. |
| Kandidat domain/koverage | FREEZE prinsip; IMPLEMENTATION aturan | A2 mengaudit mismatch eval mask=0 pada kandidat; A+ memakai V tetap. | Bila fitur invalid mengubah domain, skor dapat naik semu. | Tetapkan intersection/common domain atau batas coverage sebelum tuning. | Implementasikan aturan pemilihan parameter yang mempertimbangkan coverage. |
| RANSAC B2, dua refit global | PRETEST + IMPLEMENTATION | A1/A2/A3 memakai B2 dan dua refit; A2 P1 > P0 di ITK pilot. | C robust planar lebih tinggi; perubahan kandidat/loss bercampur. | B2 kandidat layak, belum pilihan final. | Kunci box, orientasi, ring, support, refit; verifikasi label-buta. |
| SOR dan voxel | FREEZE kandidat hanya cabang bidang | A1/P0 menggunakan SOR k20/std2, voxel5mm; pemetaan fitur pada grid tersendiri. | A2 mencampur efek preprocessing dan model permukaan. | Tegaskan cabang bidang vs fitur. | Konfirmasi urutan operasi di kode final. |
| Window/minimum titik | PRETEST | Pilot memakai 31px/min200. | Ukuran fisik bergantung jarak; ruang kandidat final belum dikunci. | Tetapkan kandidat sebelum nested CV, sama untuk semua model. | Uji kandidat dan common domain pada data pengembangan. |
| Penanganan fitur invalid | IMPLEMENTATION | A3 memproses σz hilang dengan median train fold. | Produksi membuang titik nonfinite; mungkin mengubah domain. | Imputasi σz dari train fold saja; fitur geometri tetap aturan eksplisit. | Implementasikan pipeline fold-safe dan uji mask. |
| Threshold LR | FREEZE primer p≥0,5 | A1/A3/RF A+ memakai 0,5; A1.3/A3 punya threshold diagnostik terpisah. | 0,5 belum tentu terbaik di domain lain. | Jadikan 0,5 primer; threshold terpilih sekunder jika dirancang. | Samakan teks, kode, operator >=. |
| Regularisasi α/λ | IMPLEMENTATION / persetujuan | Kode: sum-loss+λ=.01; proposal: mean-loss+α=.01. | Efek relatif penalty bergantung n. | Pilih formulasi eksplisit dan konsisten. | Persetujuan pembimbing; ubah kode/rumus hanya sesudahnya. |
| Sampling train | PRETEST / IMPLEMENTATION | Eksperimen A+ 10k/sesi; production LOFO 30k/grup; helper 60k. | Per sesi tidak sama dengan per lubang; biaya belum diukur untuk nested. | Tetapkan unit dan cap; sampel sama untuk M1–M4, stratifikasi deterministik. | Ukur runtime pilot dan catat jumlah per kelas. |
| Standardisasi/imputasi fold | FREEZE prinsip; IMPLEMENTATION | A3 menggunakan statistik training fold dan imputasi median training. | Jalur A+ belum di produksi. | Jangan fit statistik pada test atau seluruh data. | Pindahkan secara fold-local ke runner utama. |
| RF / max_features | EXPLORATORY | RF A+ dan rfsa; `1.0` tidak memulihkan M3 L04. | Satu pilot dan sensitif classifier. | Tidak masuk analisis primer; jangan tuning lebih lanjut tanpa persetujuan. | Simpan sebagai pembanding laporan internal. |
| Diagnostik L04 dan kelas×h | EXPLORATORY | rfsa menghitung σz, distribusi, recall/FPR dan validasi exact. | Pixel berkorelasi; analisis observasional satu sesi. | Pertahankan L04; hindari klaim sebab-akibat. | Ulangi diagnostik hanya sebagai analisis yang dipra-spesifikasi. |
| GROUP-8 L10/L12 | EXPLORATORY | Audit melaporkan split sensitivitas. | Mahasiswa memastikan dua lubang berbeda. | Jangan anggap satu identitas fisik. | Laporkan terpisah dari split berdasar ID sebenarnya. |
| Hpred−Hacuan | FREEZE sebagai sekunder | A1/A2 punya analisis kedalaman relatif. | Sensitif pada outlier/mask; bukan akurasi fisik. | Pertahankan sekunder dengan definisi eksplisit. | Kunci domain dan aturan max/P95. |
| Hfisik | PRETEST | Catatan pilot belum memiliki pengukuran fisik. | Mistar lima titik tidak menjamin titik terdalam. | Klaim fisik hanya jika protokol pengukuran memadai. | Tentukan titik ukur, ulangan dan operator. |
| Derau E3 untuk A+ | EXPLORATORY atau OUT OF SCOPE | E3 lama menguji cell×t_hole sintetis era volume. | Tidak menguji robustness M1–M4. | Jangan jadikan syarat utama proposal saat ini. | Minta persetujuan bila akan dibuat stress test terpisah. |
| GUI | OUT OF SCOPE untuk inferensi; demonstrasi opsional | `app.py` preview/rekam. | Tidak menguji kontribusi atau generalisasi. | Batasi pada demonstrasi yang diminta. | Tulis kebutuhan minimum bila tetap diperlukan. |
| Dataset Fan | EXPLORATORY | A1.2/A1.3/A2 lintas domain. | Berbeda kamera, jarak, label dan unit. | Jangan gabungkan dengan ITK utama. | Tandai eksploratif pada setiap pelaporan. |
| Hasil nol/negatif | FREEZE prinsip interpretasi | Pilot sering menunjukkan baseline/M1 kuat. | Data utama belum diketahui. | Kontribusi berupa evaluasi terkendali tetap sah bila hasil tidak naik. | Laporkan efek, variasi dan kondisi tanpa klaim peningkatan wajib. |

## Persetujuan yang diperlukan

1. Formula regularisasi dan arti α=0,01.
2. SOP E2, N frame, jarak, waterpass dan definisi drift.
3. V/Veval, B2, kriteria bidang dan parameter jendela.
4. Unit/cap sampling, target lubang dan kelayakan nested LOHO.
5. Peran E3, Hfisik, RF dan GUI.
