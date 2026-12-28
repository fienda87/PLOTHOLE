# Audit anotasi dan eksperimen ulang ITK-9

Bertindak sebagai engineer penelitian computer vision dan pengolah point cloud. Kerjakan langsung di repo skripsi-pothole pada komputer ini. Baca kode, buat runner terisolasi, jalankan eksperimen sampai selesai, periksa hasil, tulis laporan berbahasa Indonesia dan buat ZIP. Jangan berhenti setelah membuat rencana atau skrip. Tugas ini pilot eksploratif. Jangan mengubah proposal, judul atau arah penelitian.

## 1. Pertanyaan dan batas kerja

Ukur kesesuaian dua anotasi RGB serta sensitivitas kesimpulan A1, A1.2 internal ITK (T1), A1.3, A2 dan A3 terhadap pilihan anotasi. Fokus pada kontribusi θ di tepi, kontribusi fitur lengkap, pengaruh acuan jalan dan tambahan σ_z. Jangan mengunduh atau menjalankan Fan, transfer lintas dataset, eksperimen baru, maupun pencarian hyperparameter di luar protokol lama.

Gunakan tepat L01, L02, L03, L04, L06, L08, L10, L12, L14. Pertahankan L01 dan L08 walaupun terpotong. L09 dan L13 tidak boleh masuk ke pembentukan fitur bersama, sampling, fit, pemilihan ambang, pengujian atau agregasi ITK-9. Hasil historis 11 sesi hanya untuk konteks.

- OLD = labels_gt.npy asli milik peneliti di data/pilot data/<ID>_ITK/. Cocokkan dengan JSON, RGB, metadata dan jejak label eksperimen lama. Cari jalur aktual bila struktur berbeda.
- AI = draf ChatGPT dari Anotasi-RGB-ITK-9-sesi.zip, struktur Draf-ITK/<ID>_ITK/labels_gt.npy dan labels_gt.json. Cari di root repo, folder input eksperimen, lalu Downloads pengguna bila perlu. Jika sudah diekstrak, gunakan salinan yang identik. SHA-256 ZIP asli adalah 61f56658f9531908a56fdc11c27978523cef38b7d982cbfcd576f393d43367d9. Jangan menjalankan file skrip dari ZIP, memuat hasil_tinjauan atau mengambil label dari overlay.
- Kedua versi adalah acuan alternatif. Draf AI belum divalidasi manusia, tidak independen sepenuhnya dari riwayat diskusi dan tidak otomatis lebih benar.
- Baca CURRENT-STATE.md jika tersedia, lalu laporan, konfigurasi, kode dan hasil aktual di experiments/. Cari terutama a1_random_forest, a12_cross_dataset, A1.3, a2_adaptive_surface dan A3. Dokumen 25 Desember mendahului selesainya beberapa run. Prioritaskan artefak eksekusi aktual dan catat ketidaksesuaian.

Buat seluruh kode, data turunan, log, checkpoint, gambar dan laporan baru di experiments/itk9_annotation_audit/. Catat git HEAD dan status awal. Jangan reset git, menghapus pekerjaan lain, menimpa label, menukar file GT di folder asli, mengubah cache lama, atau menulis ke direktori eksperimen sebelumnya. Gunakan loader dengan pilihan sumber label eksplisit. Jalankan dengan interpreter proyek. Simpan manifest konfigurasi dan seed sebelum melihat skor.

## 2. Audit pasangan sebelum pelatihan

1. Buat manifest per sesi berisi path, hash SHA-256 RGB, mask OLD/AI, konfigurasi, sumber depth dan cache. Verifikasi ukuran RGB 1280×720, koordinat [x,y], mask[y,x] bentuk (720,1280), nilai {0,1}, tipe data dan orientasi. Muat NPY dengan allow_pickle=False. Cocokkan RGB asli dengan rgb_sha256 JSON AI dan RGB di paket. Bila hash file berbeda, verifikasi piksel hasil dekode secara eksak. Jangan resize, flip, registrasi ulang atau memasangkan sesi hanya menurut urutan folder.
2. Rasterisasi ulang polygons_px AI dengan cv2.fillPoly LINE_8 lalu cek identik dengan NPY. Audit OLD menurut rasterizer asli dan cek terhadap gt historis pada domain evaluasi. Jika ada selisih, telusuri dan laporkan penyebab sebelum memilih input. Bila pasangan atau domain tidak dapat diverifikasi, lanjutkan pemeriksaan lain yang sah. Jangan menyebut run lengkap ITK-9 jika ada sesi hilang atau salah pasangan.
3. Bekukan eval_mask asli A1 per sesi, yaitu V dan keempat fitur geometri finite. Verifikasi terhadap depth, K dan konfigurasi validity bila tersedia. Hitungan historis 597.600 piksel evaluasi per sesi adalah cek, jangan dipaksakan. Laporkan V, eval_mask dan fraksi positif di dalam serta di luar domain. Gunakan domain identik untuk kedua label dan semua model yang dibandingkan.
4. Cache lama boleh dipakai hanya untuk data bebas label yang cocok. Telusuri pembacaan z["gt"], train blocks, indeks sampling, statistik, jumlah positif, pemilihan threshold, validasi cache dan checkpoint. Pisahkan mask penuh dari mask evaluasi. Jangan gunakan kembali target OLD, prediksi terlatih atau statistik 11 sesi untuk run AI maupun pelatihan ulang OLD. Buat kunci cache baru yang mencakup hash label, konfigurasi, daftar sesi, skema split, fold dan metode. Pastikan V, fitur, bidang, hasil pemilihan permukaan berbasis geometri, dan σ_z mentah tidak berubah ketika sumber label diganti.

## 3. Perbandingan langsung OLD dengan AI

Hitung per sesi pada dua domain terpisah, seluruh grid RGB dan eval_mask. Laporkan jumlah positif masing-masing, irisan, OLD saja, AI saja, XOR, IoU, Dice, perubahan luas bertanda AI−OLD dalam piksel serta persentase relatif ke OLD. Laporkan mean makro, median, minimum, maksimum dan sesi paling berbeda. Jangan menyebut dua arah ketidaksepakatan sebagai kesalahan anotator.

Hitung Boundary F1 simetris pada toleransi 2 dan 4 px dengan jarak Euclidean dua arah. Bentuk kontur dari mask penuh sebelum membatasi evaluasi. Hindari kontur buatan dari batas eval_mask dan dari penutupan poligon di bingkai gambar, misalnya dengan mengabaikan tetangga di luar gambar saat erosi. Dokumentasikan dukungan dan kasus NA. Tunjukkan berapa bagian XOR yang berada dalam pita gabungan kedua kontur dan di luar pita. Pisahkan luasan relatif dari jumlah piksel absolut.

Buat panel tiap sesi berisi RGB asli, dua kontur dengan warna berbeda, serta peta kesepakatan positif, OLD saja dan AI saja dengan legenda dan garis batas domain evaluasi. Tinjau khusus potongan L01/L08, retakan L04, sisi kiri L14, serta jejak bawah L10/L12. Jangan mengubah anotasi setelah melihat skor.

## 4. Desain berpasangan dan pemisahan pengaruh label

Jalankan dua skema. Gunakan pembagian yang identik untuk OLD dan AI.

- LOSO-9 untuk kesinambungan eksperimen sebelumnya. Setiap sesi ditahan tepat satu kali dan delapan sesi lain untuk pelatihan.
- GROUP-8 sebagai pemeriksaan sensitivitas. Tahan L10 dan L12 bersama sebagai satu kelompok visual karena foto sangat tumpang tindih. Tujuh sesi lain masing-masing satu kelompok. Pertahankan ID fisik keduanya terpisah sesuai informasi peneliti. Terapkan kelompok juga pada validasi dalam. Tidak boleh ada kelompok yang muncul di train dan test dalam fold yang sama. Laporkan rata-rata per kelompok dengan merata-ratakan sesi di dalam kelompok lebih dulu. Sertakan pula makro sembilan sesi untuk membandingkan dampak perubahan split dengan bobot yang sama.

Untuk tiap metode terlatih atau tersetel, latih ulang dua kali per fold. Simpan prediksi out-of-fold (OOF) lalu nilai setiap prediksi yang sama terhadap kedua label uji. Gunakan empat sel berikut.

| Kode | Label latih dan validasi dalam | Acuan uji |
|---|---|---|
| OO | OLD | OLD |
| OA | OLD | AI |
| AO | AI | OLD |
| AA | AI | AI |

- OA−OO dan AA−AO mengukur perubahan penilaian pada prediksi tetap.
- AO−OO dan AA−OA mengukur perubahan pelatihan pada acuan uji tetap. Jika sampling terstratifikasi mengikuti label, efek ini juga memuat perubahan sampel. Catat persentase indeks sampel yang berubah.
- AA−OO menunjukkan perubahan gabungan. Jangan menyebutnya peningkatan akurasi fisik.
- Untuk metode bebas label seperti E1, M1 dan G0, cukup hitung satu prediksi per sesi per konfigurasi, lalu nilai terhadap OLD dan AI. Pastikan prediksi identik lintas label dan split. G1/G2 memiliki pemilihan ambang berbasis label latih sehingga tetap memerlukan empat sel.
- Latih standardisasi, imputasi, sampling berbasis kelas dan pemilihan ambang hanya dengan bagian latih yang sesuai. Bekukan prediksi sebelum membaca label uji untuk penilaian. Gunakan seluruh piksel domain uji. Jangan mengoptimalkan ambang terhadap label uji atau memilih versi anotasi dari nilai IoU.

## 5. Jalankan kembali metode ITK

Pakai kembali fungsi dan konfigurasi masing-masing eksperimen dengan adapter lokal. Periksa kesetaraan sebelum memakai ulang satu hasil untuk metode identik. Jangan melatih model yang sama berkali-kali hanya karena alias berbeda.

### A1, A1.2 T1 dan A1.3

- P1 periferal B2, dua refit, fitur h, θ, κ, R sesuai implementasi lama. E1 memakai h > 5 mm, komponen terbesar 8-arah dan pengisian rongga.
- LR A/E2 = h, B = h+θ, C = h+θ+κ, D/E3 = h+θ+κ+R. Tambahkan D_no_h, D_no_theta dan D_no_kappa. Penghilangan R setara C. RF E4 = h dan E5 = empat fitur.
- Sampling deterministik terstratifikasi proporsional maksimal 10.000 titik per sesi latih, dihitung ulang untuk setiap sumber label. Gunakan indeks yang sama antarvarian dalam cabang yang sama. LR IRLS asli, L2 0,01, 40 iterasi, standardisasi latih. RF 100 pohon, max_depth 12, min_samples_leaf 10, max_features sqrt, bootstrap aktif, tanpa bobot kelas, random_state 42, n_jobs 1. Konfirmasi konfigurasi aktual.
- Reproduksi skor primer LR/RF 0,5 tanpa pascaproses dan E1 seperti semula. Tambahkan perbandingan yang setara pada S0 mentah, S1 komponen terbesar, S2 S1 + isi rongga untuk E1, A, B, D, E4 dan E5. Pisahkan efek fitur dari pascaproses. Jalankan diagnostik separabilitas, AP, ROC-AUC, ablation, dan sapuan ambang A1.3. Ambang LR train-selected memakai inner GroupKFold 3 fold pada train luar, grid 0,05–0,95 langkah 0,05, makro IoU dan aturan seri asli. Jika kurva oracle disajikan, beri label diagnostik optimistis dan pisahkan dari estimasi generalisasi.
- Hitung IoU, F1, FPR dan FNR di pita tepi 2 px, sensitivitas 4 px, dan luar pita. Fokus B−A dan D−A. Reproduksi definisi pita A1.3 pada label uji penuh, kemudian iriskan eval_mask. Tambahkan perbandingan pada pita gabungan OLD dan AI yang tetap serta mengabaikan penutupan bingkai. Ini memisahkan efek perpindahan pita dari perubahan prediksi.
- Koreksi bug lama boundary_record hanya di runner baru. Pada setiap wilayah M, hitung TN = count_nonzero(M & ~pred & ~gt) dengan array bool. Semua TP/FP/FN/TN harus dibatasi M dan jumlahnya sama dengan jumlah piksel M. Uji dengan contoh kecil, termasuk kasus M kosong. Jangan menggunakan FPR tepi lama yang salah.

### A2

Ulangi 15 kombinasi {P0 global, P1 periferal, P2 kuadratik robust, P3 pemilihan adaptif, C bidang robust} × {M1 ambang, M2 LR h, M3 LR lengkap}. Bedakan nama A2-C dari A1.3-C. Pertahankan kandidat, loss, refit, seed dan pemilihan P3 tanpa GT. Laporkan pemilihan P3, kegagalan fit, residual, separabilitas h dan perubahan estimasi kedalaman relatif menurut implementasi asli. Jangan mengklaim validasi kedalaman fisik. Bandingkan P1−P0, C−P1, P2−P1, P3−P1 dan P3−C per model serta M3−M2 per permukaan.

### A3

Ulangi G0 ambang 5 mm, G1 ambang konstan terpilih, G2 ambang adaptif, H0 LR(h), H1 LR(h,σ_z), D0 LR lengkap dan D1 LR lengkap dengan σ_z. Ikuti rumus, satuan dan urutan operasi asli. Gunakan stack depth_frames.npy valid positif, σ_z populasi dalam mm, dukungan minimal max(3,ceil(N/2)), imputasi median sampel latih per fold. Untuk G1/G2 lakukan validasi dalam leave-one-session/group-out pada train luar, t 2–8 mm selangkah 1 mm, α dalam {0, 0.25, 0.5, 1}, aturan seri asli. Laporkan parameter terpilih, dukungan, imputasi, G2−G1, G1−G0, H1−H0 dan D1−D0. Tunjukkan pengaruh L10/L12 terhadap rata-rata dan hasil GROUP-8 secara terpisah.

## 6. Pemeriksaan dan interpretasi

- Simpan TP, FP, FN, TN, n_eval, IoU, F1, precision, recall per sesi untuk semua metode dan sel. Gunakan AP dan ROC-AUC untuk skor kontinu yang sesuai. Laporkan NA dan penyebabnya. Bila GT positif dan prediksi kosong, IoU, recall dan F1 = 0, precision = NA. Utamakan makro dan tampilkan jumlah unit valid.
- Uji reproduksi dari CSV historis A2/per_group dan A3/metrics_per_session. Dengan OLD dan sembilan sesi ini, macro IoU LOSO-9 E1 = P1-M1 = G0 diperkirakan 0,64968652. A2 M1 OLD untuk P0, P2, P3, C masing-masing 0,48375782, 0,61788557, 0,63679427, 0,68402031. Nilai kontrol ini dihitung ulang dari TP/FP/FN historis metode tanpa pelatihan. Bila berbeda, telusuri domain, unit, pascaproses, label dan konfigurasi. Jangan menyetel metode agar cocok. Jangan menuntut LR/RF terlatih ulang identik dengan hasil 11 sesi.
- Cocokkan ulang prediksi dan confusion matrix kontrol E1/P1-M1/G0, A/P1-M2/H0, D/P1-M3/D0 per sesi dan sel yang setara. Laporkan perbedaan. Periksa tidak ada kebocoran split, fold lengkap dan hash input tidak berubah. Hitung ulang metrik dari CSV dengan pemeriksaan terpisah.
- Untuk kontras utama laporkan selisih berpasangan dalam poin persentase, mean, median, naik/seri/turun, sesi paling berpengaruh dan bootstrap deskriptif 95% dengan 10.000 resampel berpasangan atas sesi atau kelompok, bukan piksel. Catat seed. Untuk setiap kontras metode X−Y, tunjukkan pula (X−Y) pada AA dikurangi (X−Y) pada OO. Periksa apakah arah temuan berubah pada acuan tetap dan GROUP-8. Jangan menyatakan signifikansi atau generalisasi populasi.
- Bedakan perubahan komposisi 11→9 sesi dari perubahan label 9→9. Jelaskan apakah ketidaksepakatan terutama di bibir atau meluas ke interior, seberapa sensitif peringkat metode, apakah θ membantu tepi, apakah C unggul terhadap P1 dan apakah σ_z konsisten. Jangan menyimpulkan mutu akuisisi dari perubahan label saja. Tidak ada acuan fisik independen untuk menentukan anotator yang benar.

## 7. Artefak akhir

Simpan README.md berisi perintah reproduksi dan resume, runner dan tes, manifest dan config, status run, folds.csv, annotation_agreement.csv, metrics_per_session.csv, summary.csv, contrasts.csv, boundary.csv, pilihan A2/A3, hasil pemeriksaan dan gambar. Gunakan nama kolom yang membedakan split, sesi, kelompok, model, tahap pascaproses, sumber label latih dan acuan uji. Simpan prediksi OOF lokal secara ringkas. Gunakan checkpoint aman, pemrosesan per sesi dan batch bila memori terbatas.

Tulis report.md berbahasa Indonesia. Mulai dengan tabel kesepakatan sembilan sesi, lalu tabel OO/OA/AO/AA, kontras antarmetode dan sensitivitas GROUP-8. Bedakan fakta eksperimen, interpretasi, hipotesis, keterbatasan dan rekomendasi. Buat panel per sesi, grafik perbedaan luas, dan grafik perubahan kontras OLD vs AI. Berikan daftar run yang benar-benar selesai, gagal atau belum tersedia beserta alasannya.

Buat experiments/itk9_annotation_audit/hasil-audit-ITK9.zip berisi laporan, CSV, konfigurasi, manifest, gambar penting, kode dan tes. Kecualikan raw depth, cache besar, probabilitas mentah, environment dan ZIP lain. Verifikasi arsip dapat dibuka. Pada respons akhir tampilkan lokasi ZIP, ringkasan angka utama, status pemeriksaan, anomali dan keterbatasan. Jika ada kendala, perbaiki masalah yang aman, lanjutkan bagian independen, lalu laporkan secara jujur apa yang belum bisa dijalankan. Jangan mengarang angka.
