# A3 — Apakah variasi kedalaman antar-frame membantu segmentasi lubang jalan?

Kerjakan eksperimen pilot ini di repo skripsi-pothole yang sedang terbuka. Saya mengizinkan kamu membuat kode khusus A3, menguji, menjalankan eksperimen A3 sampai selesai, menganalisis hasil aktual dan menulis laporan berbahasa Indonesia. Jangan berhenti pada rencana atau pembuatan skrip. Bila ada hambatan, selesaikan bagian yang masih sah dan sebutkan bagian yang belum dapat diuji. Jangan membuat angka pengganti.

## 1. Isolasi pekerjaan paralel

- A1.3 dan A2 mungkin sedang berjalan di checkout yang sama. Baca AGENTS.md bila ada, CURRENT-STATE.md terlebih dahulu di paket konteks bila tersedia, lalu dokumentasi akuisisi, kode capture dan implementasi serta laporan A1 dan A1.2 yang sudah selesai. Cari lokasi sebenarnya. Utamakan kode dan artefak A1 yang dapat diverifikasi untuk mereplikasi kontrol. Catat ketidaksesuaian dengan catatan lama.
- Seluruh keluaran, kode baru, log, cache, file sementara dan hasil A3 hanya di experiments/a3_uncertainty/. Gunakan run ID dan checkpoint atomik per sesi, lanjutkan hanya jika konfigurasi, input dan kode relevan cocok. Jangan menimpa hasil lama. Abaikan perubahan agen lain. Jangan menjalankan ulang A1, A1.2, A1.3, A2, pipeline akuisisi atau eksperimen lain. Jangan membaca hasil sementara A1.3/A2 atau menunggu pemenang A2.
- Perlakukan data, anotasi, modul inti, proposal, konfigurasi bersama dan cache A1/A1.2 sebagai read-only. Pastikan impor modul tidak memicu eksperimen atau menulis cache bersama. Jangan mengubah dependensi bersama, melakukan operasi tulis Git, menghentikan proses lain, mengakses jaringan atau mengunggah data.
- Gunakan Python environment proyek yang ada. Set PYTHONDONTWRITEBYTECODE=1, OMP_NUM_THREADS=1, OPENBLAS_NUM_THREADS=1, MKL_NUM_THREADS=1 dan NUMEXPR_NUM_THREADS=1 sebelum impor. Gunakan satu proses komputasi, tanpa multiprocessing, target RAM proses sekitar 800 MB. Baca stack dengan mmap_mode='r', proses per blok baris, simpan ringkasan kecil dan sampel latih. Prediksi dan agregasikan satu sesi uji pada satu waktu. Jika RAM sempit, perkecil blok dan simpan checkpoint. Jangan memaksakan tiga pekerjaan berat sekaligus jika sistem mulai kehabisan memori.

## 2. Pertanyaan dan batas eksperimen

Pertanyaan utama adalah apakah menambahkan simpangan baku temporal kedalaman per piksel (σ_z) ke regresi logistik h, θ, κ, R meningkatkan IoU rata-rata per sesi pada data OAK-D Lite ITK. Pertanyaan sekunder adalah apakah σ_z membantu LR sederhana dengan h saja dan apakah ambang adaptif mengalahkan ambang konstan yang juga disetel pada data latih.

σ_z mengukur variasi kedalaman sepanjang waktu pada piksel yang sama. Ini proksi kestabilan pengukuran. Jangan menyamakannya dengan galat terhadap kedalaman fisik, ketidakpastian median, ketidakpastian h, roughness spasial R atau akurasi kamera. Derau bersama antar-piksel, bias sistematis, pergeseran registrasi RGB-depth dan kesalahan bidang bisa memengaruhi interpretasi. Jangan menganggap frame independen atau membagi σ_z dengan akar N.

Gunakan 11 sesi ITK A1 persis, yaitu L01, L02, L03, L04, L06, L08, L09, L10, L12, L13 dan L14. Cocokkan ID ke direktori lewat manifest A1. Jangan menebak dari urutan folder. Tetap sertakan L09 dan sesi sulit. Jangan gunakan 17 kelompok visual Fan sebagai pengulangan temporal. Jangan menggantikan σ_z dengan variasi antar-sudut pandang, derau sintetik atau angka rata-rata dari uji bidang datar.

## 3. Audit dan replikasi kontrol

1. Catat versi kode, paket, seed, konfigurasi, daftar sesi, ketersediaan data, bentuk array, satuan, orientasi, keselarasan koordinat dan hubungan indeks titik ke grid. Tulis protokol dan grid kandidat ke config sebelum melihat skor A3.
2. Bekukan bidang periferal B2 dari A1 dengan dua refit global, mask validitas V, h positif ke dalam cekungan, θ, κ, R, GT dan indeks yang sama dengan A1. Gunakan cache terverifikasi bila tersedia. Jika perlu hitung ulang hanya input untuk A3 dengan metode A1 di direktori A3. Jangan memakai GT untuk bidang, fitur, ROI, V atau pembuatan σ_z. GT latih boleh untuk sampling, pelatihan dan pemilihan ambang pada sesi latih. GT uji hanya untuk evaluasi dan diagnosis setelah prediksi dikunci.
3. Cocokkan jumlah titik V dan GT positif per sesi dengan artefak A1. Periksa juga kasus depth tak valid dan bagaimana A1 menangani fitur lokal hilang. Jangan mengasumsikan 597.600 titik selalu valid tanpa verifikasi. Jika evaluasi A1 ternyata berbeda dari V terdokumentasi, jelaskan perbedaannya dan pertahankan satu domain evaluasi yang sama untuk semua perbandingan A3. Jangan diam-diam memperbaiki kontrol hingga skor berubah.
4. Cek IoU makro 11 sesi terhadap A1 sampling baru. E1 = 0,6019, E2 LR(h) = 0,5984, E3 LR(h, θ, κ, R) = 0,5914. Periksa juga per sesi jika tersedia. Target reproduksi empat desimal. Jika berbeda, telusuri sebab tanpa menyetel metode agar cocok. Bila masih berbeda, tampilkan selisih dan beri status reproduksi. Jika prosedur pasangan internal tetap valid, laporkan terpisah sebagai hasil internal A3. Bila urutan piksel, GT atau satuan tidak bisa diverifikasi, blokir bagian yang terdampak.

## 4. Definisi σ_z dan data hilang

- Periksa capture.py. Ekspektasi depth_frames.npy adalah uint16 berukuran N × H × W dalam mm, 0 invalid. depth_median.npy biasanya float32 dalam meter dan depth_std.npy dalam mm. Verifikasi kode aktual dan metadata. Konversi satuan hanya sekali. Jangan melakukan operasi kuadrat dengan uint16.
- Hitung n_valid per piksel dan simpangan baku populasi (ddof=0) dari pembacaan kedalaman valid antar-frame, dengan nilai nol dan nonfinite dikeluarkan. Cocokkan secara numerik dengan depth_std.npy pada piksel bersesuaian. Laporkan deviasi, satuan dan kemungkinan penyebab jika berbeda. Gunakan perhitungan dari stack sebagai sumber primer. Jangan membuang nilai besar yang sah hanya karena merugikan hasil.
- Aturan pilot yang ditetapkan sebelum melihat skor adalah n_valid ≥ max(3, ceil(N/2)) dan σ_z finite. Nilai σ_z nol dengan dukungan cukup sah. Nilai yang dukungannya kurang ditandai missing. Untuk semua metode yang memerlukan σ_z, imputasi dengan median σ_z teramati dari sampel latih outer fold saja. Jangan menambahkan indikator missing ke model utama. Jangan menghapus titik dari V atau memberi nilai nol otomatis. Laporkan persentase imputasi per sesi, di dalam dan di luar GT.
- Jika satu sesi sama sekali tidak memiliki stack, cari data hitungan valid per piksel dan std ekuivalen yang dapat diverifikasi. Jika tidak tersedia, tandai sesi tidak dapat diuji untuk A3. Jangan mengimputasi seluruh sesi. Hitung ulang semua pasangan pada himpunan sesi identik yang layak, sebutkan n aktual dan batasi klaim. Jika tidak ada σ_z tepercaya dari data latih, tandai fold yang terdampak dan jangan melaporkan evaluasi lengkap.
- Tulis tabel audit berisi N, jumlah V, proporsi GT, proporsi sampel dengan dukungan cukup, P10/P50/P90/P99 σ_z sebelum imputasi, n_valid dan informasi drift yang tersedia. Tandai UNKNOWN bila tidak tercatat.

## 5. Model dan evaluasi berpasangan

Gunakan leave-one-session-out. Satu sesi uji ditahan sepenuhnya pada setiap outer fold. Identitas lubang fisik belum terverifikasi, jadi laporkan sebagai evaluasi per sesi. Periksa potensi duplikasi fisik jika metadata tersedia. Jangan membagi titik acak untuk membentuk train/test.

| ID | Metode | Fungsi |
|---|---|---|
| G0 | h_mm > 5 | Replikasi E1 |
| G1 | h_mm > t | Ambang konstan terpilih dari sesi latih |
| G2 | h_mm > t + α × σ_z_mm | Ambang adaptif terpilih dari sesi latih |
| H0 | LR(h) | Replikasi E2 |
| H1 | LR(h, σ_z) | Kontribusi σ_z di atas h |
| D0 | LR(h, θ, κ, R) | Replikasi E3 |
| D1 | LR(h, θ, κ, R, σ_z) | Kontribusi σ_z di atas fitur lengkap |

Untuk G0/G1/G2, pakai aturan strict > dan pascaproses E1 identik, termasuk komponen 8-arah terbesar, pengisian lubang dan pembatasan V sesuai implementasi. Prediksi kosong harus tetap dinilai. Terapkan prosedur LR A1 secara identik pada H0/H1/D0/D1, tanpa menambahkan pascaproses baru.

Untuk LR, pakai sampling proporsional terstratifikasi 10.000 titik per sesi latih seperti A1, seed dan indeks latih yang sama untuk keempat varian dalam setiap fold. Gunakan solver A1, standardisasi hanya dari train, L2 0,01, intersep tanpa penalti, tanpa bobot kelas dan ambang probabilitas 0,5. Tangani fitur konstan dengan aman. Rekam konvergensi dan koefisien σ_z terstandardisasi. Prediksi semua titik V sesi uji. Jangan menambah RF, tuning LR atau fitur lain.

Untuk G1 dan G2, gunakan t dalam {2, 3, 4, 5, 6, 7, 8} mm. G1 memakai α=0. G2 memilih α dalam {0, 0.25, 0.5, 1.0}. α=0 membuat G2 bisa kembali ke ambang konstan. Ini grid pilot, bukan konstanta sensor. Maksimalkan mean IoU per sesi dalam inner leave-one-session-out hanya pada sesi latih outer fold. Nilai parameter tetap langsung pada setiap sesi validasi dalam. Jika perlu imputasi, hitung mediannya tanpa sesi validasi dalam maupun sesi uji luar. Pada skor seri dalam toleransi 1e-10, pilih α lebih kecil, lalu t terdekat ke 5, lalu t lebih kecil. Terapkan pasangan terpilih sekali pada sesi uji luar. Simpan pilihan per fold. Perhitungan kandidat yang identik boleh di-cache jika tidak ada dependensi pada sesi yang ditahan. Jangan memilih parameter berdasarkan hasil uji.

## 6. Diagnosis dan analisis

- Per metode dan sesi, catat TP, FP, FN, TN, IoU kelas lubang, precision, recall dan F1. Ikuti konvensi A1 untuk penyebut nol dan jelaskan. Pastikan jumlah confusion matrix sama dengan ukuran V. Laporkan macro dengan bobot sama per sesi.
- Kontras utama D1 − D0. Kontras sekunder H1 − H0 dan G2 − G1. G1 − G0 menunjukkan pengaruh penyetelan ambang. G2 − G0 hanya konteks. Jika G2 unggul terhadap G0 saja, jangan menyimpulkan σ_z membantu. Hitung frekuensi pemilihan α=0.
- Sajikan ΔIoU dan ΔF1 per sesi dalam poin persentase, mean, median, jumlah menang/seri/kalah, perubahan precision/recall dan sesi paling berpengaruh. Laporkan rentang mean ΔIoU bila satu sesi dikeluarkan bergantian dari agregasi prediksi out-of-fold, tanpa melatih ulang. Jangan menghapus sesi dari hasil utama. Bila menghitung interval bootstrap, resample pasangan sesi, seed 42, 10.000 replikasi dan tandai deskriptif karena jumlah sesi kecil dan data latih antarfold tumpang tindih.
- Setelah semua prediksi dikunci, cek apakah σ_z tinggi berkaitan dengan kesalahan D0. Bandingkan kuartil rendah vs tinggi σ_z teramati per sesi. Hitung FPR=FP/(FP+TN) dan FNR=FN/(FN+TP) terpisah, jumlah titik dan penyebutnya. Ulangi ringkas pada strata |h_mm−5| ≤ 2 vs > 2 dan pita tepi GT ≤ 2 px vs bagian lain. Definisikan tepi dari mask GT penuh sebelum irisan dengan V agar tepi invalid tidak menjadi batas lubang palsu. Tandai strata kosong atau kuartil tumpang tindih akibat ties sebagai tidak informatif. Pita ini hanya untuk diagnosis. Hindari kesimpulan sebab akibat.
- Jelaskan apakah perubahan berasal dari FP yang berkurang, FN yang meningkat atau keduanya. Bedakan kasus σ_z berkaitan dengan galat tetapi tidak meningkatkan prediksi dari kasus peningkatan konsisten. Bahas L09 tanpa menjadikan hasilnya alasan otomatis untuk membuang data. Jangan menyatakan bahwa σ_z dapat memperbaiki bidang yang salah hanya berdasarkan skor.

## 7. Pengujian, keluaran dan batas selesai

Uji minimal dengan array kecil sebelum run penuh. Pastikan nol invalid diabaikan, kedalaman konstan memberi σ_z nol, dukungan rendah memicu imputasi train-only, pemetaan grid benar, α=0 memberi mask identik dengan G1 pada t sama dan t=5 memberi G0. Pastikan indeks train/test terpisah, V identik dan mengubah label uji tidak memengaruhi parameter maupun prediksi fold tersebut. Verifikasi ulang agregat dari CSV sesudah run.

Simpan di experiments/a3_uncertainty/ dengan struktur yang mudah dilanjutkan. Sediakan README dengan perintah Windows untuk menjalankan atau melanjutkan, kode dan tes, config.json, audit.csv, folds.csv, metrics_per_session.csv, paired_deltas.csv, sigma_diagnostics.csv, summary.json dan report.md. File JSON harus valid, gunakan null untuk nilai yang tidak tersedia. Sertakan satu grafik ΔIoU per sesi untuk tiga kontras jika dependensi tersedia.

Akhiri report.md dengan jawaban singkat untuk empat pertanyaan berikut.

1. Apakah variasi temporal berkaitan dengan kesalahan segmentasi pada kedalaman dan lokasi tepi yang sebanding?
2. Apakah σ_z menambah informasi pada LR lengkap maupun LR(h)?
3. Apakah ambang adaptif membantu setelah pengaruh penyetelan ambang konstan dikendalikan?
4. Apakah hasilnya konsisten antarsesi dan cukup menjanjikan untuk dibahas dengan pembimbing, lemah atau belum dapat dinilai?

Pisahkan fakta eksperimen, interpretasi, keterbatasan dan rekomendasi. Tidak ada target kenaikan skor wajib. Terima hasil negatif. Jangan menyatakan novelty, signifikansi statistik, generalisasi ke Fan atau perubahan arah skripsi. Hentikan eksplorasi setelah A3. Jangan membuka A3.1, eksperimen gabungan A2×A3 atau fusi RGB.

Di terminal tampilkan status eksekusi, jumlah sesi dan fold, hasil tes, reproduksi kontrol, tabel makro tujuh metode, tiga ΔIoU berpasangan, frekuensi α=0, masalah yang tersisa serta lokasi absolut report.md. Bedakan hasil run penuh, parsial dan bagian yang belum dijalankan.
