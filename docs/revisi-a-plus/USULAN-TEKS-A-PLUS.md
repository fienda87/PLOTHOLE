# USULAN-TEKS-A-PLUS

> Redaksi siap ditinjau, bukan naskah final. 2026-12-27. Hanya bagian yang berubah; bagian yang sudah sesuai tidak ditulis ulang.
> Semua angka hasil memakai penanda `[……]`; **tidak ada angka pilot di Bab I–III**. Klaim sitasi baru harus diverifikasi ke sumber primer sebelum masuk naskah.

---

## BAGIAN A — BAB I

### A.1 Judul kerja (usulan)
**Evaluasi Kontribusi Fitur Geometri Lokal dan Variasi Temporal Kedalaman terhadap Segmentasi Lubang Jalan per Titik pada Point Cloud OAK-D Lite**

### A.2 1.1 Latar Belakang — paragraf penghubung (sisipkan setelah paragraf kamera stereo/OAK-D Lite)
> Median kedalaman pada suatu piksel merangkum posisi permukaan dalam satu nilai, tetapi tidak memuat seberapa besar pembacaan kedalaman berubah antarbingkai ketika kamera dan objek dijaga tetap. Dua rangkaian kedalaman dapat memiliki median yang sama pada suatu piksel namun berbeda variasi antarbingkainya. Perbedaan variasi tersebut tidak dengan sendirinya menunjukkan galat atau akurasi sensor, sebab ia hanya menggambarkan sebaran pembacaan pada kondisi perekaman tertentu. Meskipun demikian, informasi tersebut berpotensi membantu pemisah antara titik lubang dan bukan lubang apabila digabungkan dengan kedalaman relatif dan fitur geometri lokal. Oleh karena itu, penelitian ini memeriksa apakah penambahan ukuran variasi temporal kedalaman per piksel memberikan perubahan kinerja segmentasi setelah kedalaman relatif tersedia, baik dengan maupun tanpa fitur geometri lokal.

### A.3 1.1 — paragraf celah penelitian (pengganti paragraf celah berbasis urutan ablasi/LOO)
> Penelitian terdahulu mengenai segmentasi lubang jalan pada point cloud telah memakai kedalaman relatif dan fitur geometri lokal, termasuk sudut normal, kelengkungan, dan kekasaran permukaan. Namun, bukti empiris mengenai nilai tambah informasi temporal kedalaman per piksel masih terbatas. Ablasi yang menambahkan atau menghilangkan fitur satu per satu juga sulit ditafsirkan sebagai kontribusi masing-masing fitur karena urutan penambahan dan korelasi antarf-fitur memengaruhi hasil. Karena itu, penelitian ini tidak menempatkan penghilangan satu fitur sebagai pertanyaan utama. Penelitian ini mengukur kontribusi kelompok informasi melalui empat model: kedalaman relatif saja, kedalaman relatif dengan geometri lokal lengkap, kedalaman relatif dengan variasi temporal kedalaman, serta kombinasi keduanya. Dengan cara ini, pertanyaan yang diajukan adalah apakah geometri lokal dan variasi temporal kedalaman menambah informasi ketika digabungkan pada model dasar, bukan atribusi sebab pada tiap fitur.

### A.4 1.1 — kalimat penutup cakupan (pengganti kalimat "empat jenis fitur geometri lokal")
> Penelitian ini mengevaluasi tiga fitur geometri lokal (sudut normal, kelengkungan, dan kekasaran permukaan) bersama kedalaman relatif terhadap bidang jalan, serta satu ukuran variasi temporal kedalaman per piksel yang bukan merupakan fitur geometri lokal. Seluruh data berasal dari rekaman OAK-D Lite di lingkungan ITK dengan label anotasi manual.

### A.5 1.2 Perumusan Masalah (pengganti dua butir)
> Objek evaluasi penelitian ini adalah segmentasi biner per titik pada point cloud OAK-D Lite, dengan rumusan masalah sebagai berikut.
> 1. Bagaimana perubahan IoU dan F1 ketika sudut normal, kelengkungan, dan kekasaran ditambahkan secara bersama pada model kedalaman relatif, baik tanpa maupun dengan informasi variasi temporal kedalaman?
> 2. Bagaimana perubahan IoU dan F1 ketika variasi temporal kedalaman ditambahkan pada model kedalaman relatif saja dan pada model yang juga menggunakan ketiga fitur geometri lokal?

### A.6 1.3 Tujuan Penelitian (pengganti)
> Tujuan penelitian ini adalah sebagai berikut.
> 1. Mengukur perubahan IoU dan F1 akibat penambahan sudut normal, kelengkungan, dan kekasaran secara bersama pada model kedalaman relatif, baik tanpa maupun dengan variasi temporal kedalaman.
> 2. Mengukur perubahan IoU dan F1 akibat penambahan variasi temporal kedalaman pada model kedalaman relatif saja dan pada model yang telah memuat ketiga fitur geometri lokal.

### A.7 1.4 Manfaat Penelitian (pengganti)
> Manfaat yang diharapkan dari penelitian ini adalah sebagai berikut.
> a. Manfaat teoretis: memberikan bukti empiris tentang kontribusi kelompok fitur geometri lokal dan informasi variasi temporal kedalaman pada segmentasi biner lubang jalan dari point cloud kamera stereo pasif, khususnya pada kondisi perekaman yang diuji.
> b. Manfaat praktis: menunjukkan konfigurasi masukan yang bekerja pada kondisi pengujian sebagai dasar identifikasi titik lubang dari point cloud OAK-D Lite. Analisis pendukung berupa peta letak kesalahan dan perbandingan estimasi kedalaman maksimum membantu mengenali keadaan ketika skor segmentasi tinggi masih disertai perbedaan estimasi kedalaman yang perlu diperiksa.

### A.8 1.5 Batasan Penelitian — butir yang direvisi/ditambah
> **Butir g (pengganti butir "seluruh fiturnya terhitung"):** Evaluasi utama memakai dua domain bertingkat. `V_depth` adalah himpunan titik yang memenuhi validitas kedalaman, margin, dan rentang kedalaman sesuai protokol penelitian; `V_eval` adalah titik dalam `V_depth` yang memiliki `h, θ, κ, R` tersedia dan finite. Titik tanpa kedalaman valid dikeluarkan dari `V_depth`; titik dengan fitur geometri lokal tidak valid dikeluarkan secara konsisten dari `V_eval` untuk semua konfigurasi. Tidak dilakukan imputasi kedalaman mentah maupun fitur geometri lokal. Untuk titik dalam `V_eval` yang hanya kekurangan `σz` karena dukungan pembacaan temporal kurang dari `max(3, ceil(T/2))`, titik dipertahankan dan hanya `σz` yang diisi dengan median `σz` teramati dari sampel latih fold terkait sebelum standardisasi. Statistik imputasi dan standardisasi dihitung ulang pada setiap fold latih, termasuk fold dalam. Tidak ada imputasi untuk seluruh sesi yang kehilangan data temporal. Baseline, M1–M4, dan RF apabila dipakai sebagai pemeriksaan sensitivitas dievaluasi pada `V_eval` yang identik. Cakupan `V_depth`, `V_eval`, dan proporsi imputasi dilaporkan per sesi, termasuk di dalam dan di luar anotasi.
>
> **Butir h (pengganti):** Data segmentasi hanya berasal dari rekaman OAK-D Lite di sekitar ITK dengan anotasi manual mahasiswa. Kondisi pengujian terbatas pada kamera stereo pasif statis di tripod, aspal kering, dan satu lubang sasaran per pengamatan. Hasil tidak diklaim berlaku lintas perangkat, wilayah, atau dataset lain.
>
> **Butir tambahan σz:** Variasi temporal kedalaman didefinisikan sebagai simpangan baku populasi (ddof=0) pembacaan kedalaman valid antarbingkai pada piksel terdaftar yang sama, dalam milimeter, dengan jumlah bingkai T dan syarat dukungan `n_i ≥ max(3, ceil(T/2))`. Ukuran ini bukan galat absolut, bukan akurasi sensor, bukan probabilitas kelas, dan bukan ketidakpastian bidang.
>
> **Catatan operasional:** Ambang dukungan temporal 50% (`max(3, ceil(T/2))`) dan asumsi jalan utuh sedikitnya 50% piksel valid merupakan keputusan operasional penelitian, bukan standar universal dan bukan nilai optimal yang diklaim tanpa bukti. Pemeriksaan asumsi dilakukan tanpa bergantung pada hasil model.
>
> **Koreksi kalimat lingkup:** Evaluasi utama berupa label per titik (lubang/bukan lubang). Analisis kedalaman maksimum dan letak kesalahan bersifat pendukung dan tidak membentuk rumusan masalah atau tujuan tersendiri.

### A.9 1.6 Kerangka Penelitian — narasi pengganti
> Penelitian ini bertitik tolak pada dua jenis informasi yang diperoleh dari rangkaian kedalaman terdaftar pada kamera statis. Pertama, median kedalaman antarbingkai membentuk peta kedalaman yang dipakai untuk membangun point cloud, bidang referensi, kedalaman relatif h, serta fitur geometri lokal θ (sudut normal), κ (kelengkungan), dan R (kekasaran). Kedua, pembacaan kedalaman valid antarbingkai pada piksel yang sama dipakai untuk menghitung variasi temporal kedalaman σz. Kedua jalur dicocokkan melalui indeks piksel. Titik dengan kedalaman valid, margin, dan rentang kedalaman membentuk `V_depth`; titik di dalamnya yang memiliki `h, θ, κ, R` finite membentuk `V_eval`. Empat model regresi logistik dibandingkan pada `V_eval` yang sama: M1 (h), M2 (h, θ, κ, R), M3 (h, σz), dan M4 (h, θ, κ, R, σz). Perbandingan M2−M1 dan M4−M3 menjawab kontribusi gabungan geometri lokal; perbandingan M3−M1 dan M4−M2 menjawab kontribusi informasi temporal kedalaman. Label manual per titik dan pemisahan berdasarkan lubang fisik dipakai agar evaluasi tidak bergantung pada titik dari lubang yang sama. Baseline RANSAC dan ambang kedalaman dibandingkan secara terpisah. Bidang referensi memakai B2 periferal tetap dengan dua refit global yang sama untuk semua model; B2 tidak membatasi domain segmentasi.

### A.10 Gambar 1.1 — teks kotak dan panah pengganti
- Kotak 1: "Rangkaian citra & kedalaman OAK-D Lite (kamera statis, T bingkai)"
- Panah bercabang dua:
  - Cabang A: "Median kedalaman → point cloud → bidang referensi (B2 periferal + 2 refit global) → h, θ, κ, R"
  - Cabang B: "Bacaan kedalaman valid antarbingkai per piksel → σz (mm)"
- Kotak penggabung: "Pencocokan indeks piksel → V_depth → V_eval (h, θ, κ, R finite)"
- Kotak model: "M1: h | M2: h, θ, κ, R | M3: h, σz | M4: h, θ, κ, R, σz"
- Panah evaluasi: "LR linear, L2 0,01, ambang 0,5 → IoU & F1 per lubang + selisih berpasangan"
- Kotak pembanding terpisah (garis putus-putus): "Baseline: RANSAC + ambang kedalaman"
- Kotak pendukung (opsional, garis putus-putus): "Analisis pendukung: letak kesalahan, kedalaman maksimum dua masker, derau sintetis"
- Hapus kotak/panah: "validasi dataset eksternal/Fan/E4", "LOO fitur", "tujuh konfigurasi".

### A.11 Abstrak — DRAF (dikunci setelah seluruh isi konsisten; tanpa angka)
**Abstrak (Indonesia)**
> Segmentasi lubang jalan pada point cloud diperlukan untuk membedakan titik permukaan lubang dari permukaan jalan. Kamera stereo pasif menyediakan kedalaman relatif, tetapi pembacaan kedalaman juga bervariasi antarbingkai pada piksel yang sama. Penelitian ini mengevaluasi kontribusi gabungan fitur geometri lokal (sudut normal, kelengkungan, kekasaran) dan variasi temporal kedalaman terhadap segmentasi biner per titik pada point cloud OAK-D Lite. Data dikumpulkan di sekitar ITK pada kondisi aspal kering, kamera statis, satu lubang sasaran per pengamatan, dan dianotasi manual per titik. Variasi temporal kedalaman dihitung sebagai simpangan baku populasi pembacaan valid antarbingkai per piksel. Empat model regresi logistik linear dibandingkan pada himpunan titik evaluasi bersama `V_eval` yang sama: kedalaman relatif saja (M1), ditambah geometri lokal (M2), ditambah variasi temporal (M3), dan ditambah keduanya (M4). Perbandingan M2−M1 dan M4−M3 mengukur kontribusi geometri lokal, sedangkan M3−M1 dan M4−M2 mengukur kontribusi variasi temporal kedalaman. Evaluasi memakai validasi silang yang menyisihkan lubang fisik, metrik IoU dan F1 per lubang beserta makronya, serta selisih berpasangan. Hasil menunjukkan `[hasil utama]`. Penelitian ini terbatas pada satu perangkat dan satu lingkungan perekaman sehingga tidak mengklaim generalisasi lintas perangkat atau dataset.

**Abstract (English)**
> Pothole segmentation on point clouds is needed to distinguish pothole points from road-surface points. A passive stereo camera provides relative depth, yet depth readings may also vary across frames at the same pixel. This study evaluates the joint contribution of local geometric features (surface normal angle, curvature, and roughness) and temporal depth variation to per-point binary pothole segmentation on OAK-D Lite point clouds. Data were acquired around ITK under dry asphalt, a static camera, one target pothole per acquisition, and manually annotated per point. Temporal depth variation was computed as the population standard deviation of valid per-pixel readings across frames. Four linear logistic regression models were compared on the same joint evaluation set (`V_eval`): relative depth alone (M1), plus local geometry (M2), plus temporal variation (M3), and plus both (M4). Contrasts M2−M1 and M4−M3 measure the contribution of local geometry, whereas M3−M1 and M4−M2 measure the contribution of temporal depth variation. Evaluation used leave-one-physical-pothole-out cross-validation, per-pothole and macro IoU and F1, and paired differences. Results show `[main findings]`. The study is limited to one device and one acquisition environment and does not claim generalization across devices or datasets.

**Kata kunci:** segmentasi lubang jalan; point cloud; OAK-D Lite; regresi logistik; variasi temporal kedalaman.
**Keywords:** pothole segmentation; point cloud; OAK-D Lite; logistic regression; temporal depth variation.

---

## BAGIAN B — BAB II

### B.1 2.3 Kamera Stereo Pasif — paragraf tambahan (setelah penjelasan galat jarak)
> Kedalaman hasil stereo pasif bergantung pada kecocokan antarfitur dan disparitas yang dapat berubah antarframe, khususnya pada permukaan bertekstur rendah atau berair. Fu dkk. (2026) melaporkan bahwa disparitas yang tidak andal dapat menghasilkan mask lubang yang tidak lengkap dan mengusulkan pemodelan ketidakpastian dalam fusi multimodal. Temuan tersebut dipakai di sini sebagai motivasi bahwa keandalan informasi kedalaman perlu diperhatikan, bukan sebagai dasar rumus variasi temporal kedalaman per piksel ataupun sebagai klaim kinerja pada OAK-D Lite. Studi tersebut juga membahas objek berair, sedangkan penelitian ini terbatas pada aspal kering.

### B.2 2.7 — judul dan pengantar baru
**2.7 Fitur Geometri Lokal dan Variasi Temporal Kedalaman**
> Subbab 2.7.1–2.7.4 membahas empat besaran geometri lokal yang diturunkan dari point cloud: kedalaman relatif h, sudut normal θ, kelengkungan κ, dan kekasaran R. Subbab 2.7.5 membahas besaran temporal σz yang diturunkan dari rangkaian kedalaman antarbingkai. σz bukan fitur geometri lokal dan tidak diturunkan dari peta median.

### B.3 2.7.5 Variasi Temporal Kedalaman (baru)
> Misalkan suatu sesi perekaman terdiri atas T bingkai terdaftar pada kamera dan objek yang dijaga tetap, dan N menyatakan jumlah lubang fisik dalam penelitian. Untuk piksel i, misalkan `d_{i,1}, …, d_{i,n_i}` adalah pembacaan kedalaman valid pada piksel tersebut, dengan pembacaan valid didefinisikan sebagai nilai berhingga dan lebih besar dari nol. Jumlah pembacaan valid n_i dapat berbeda antarpiksel. Variasi temporal kedalaman pada piksel i didefinisikan sebagai simpangan baku populasi:
>
> σz_i = sqrt( (1/n_i) Σ_{k=1}^{n_i} (d_{i,k} − d̄_i)^2 ),  dengan  d̄_i = (1/n_i) Σ_{k=1}^{n_i} d_{i,k},   (2.x)
>
> dan hanya dihitung bila `n_i ≥ max(3, ceil(T/2))`. Sumber data adalah `depth_frames.npy` atau stack asli ekuivalen; `T` adalah jumlah frame aktual sesi; bacaan valid adalah nilai finite dan `z > 0`; perhitungan memakai floating point. Satuan σz adalah milimeter. Nilai σz = 0 sah apabila dukungan pembacaan cukup dan seluruh bacaan sama. σz dihitung terhadap rata-rata pembacaan valid, tidak dibagi dengan akar jumlah frame, dan tidak dihitung dari satu peta median karena median merangkum posisi pusat, bukan sebaran antarbingkai. Ambang dukungan 50% merupakan keputusan operasional penelitian, bukan standar universal atau nilai optimal tanpa bukti.
>
> **Arti simbol.** `T` = jumlah bingkai sesi; `N` = jumlah lubang fisik; `n_i` = jumlah pembacaan kedalaman valid pada piksel i; `d_{i,k}` = kedalaman pembacaan ke-k pada piksel i; `d̄_i` = rata-rata pembacaan valid pada piksel i; `σz_i` = variasi temporal kedalaman piksel i (mm).
>
> **Pembedaan istilah.** (1) `R` adalah RMS residu lokal fitur geometri spasial terhadap bidang/lingkungan lokalnya. (2) `σ_spasial` adalah sebaran spasial nilai di sekitar piksel. (3) `σ_drift` adalah simpangan baku pergeseran/penyimpangan sistematis antarsesi atau antarwaktu yang lebih panjang, bukan sebaran bacaan antarbingkai dalam satu sesi. (4) `σz` adalah sebaran bacaan kedalaman antarbingkai pada piksel yang sama dalam satu sesi. (5) `σ(·)` adalah fungsi sigmoid pada regresi logistik. Istilah-istilah ini tidak boleh disamakan.
>
> **Batas tafsir.** σz menggambarkan kestabilan pembacaan kedalaman pada kondisi perekaman, bukan galat absolut terhadap acuan, bukan akurasi sensor, bukan probabilitas kelas, dan bukan ketidakpastian bidang referensi. Pembacaan yang stabil dapat tetap menyimpang dari nilai sebenarnya, sehingga σz kecil tidak dengan sendirinya berarti kedalaman akurat.

### B.4 2.8 Regresi Logistik — paragraf tambahan
> Regresi logistik dipakai sebagai alat uji ablasi linear tanpa suku interaksi. Penalti L2 ditetapkan 0,01, intersep tidak dikenai penalti, ambang keputusan ditetapkan P ≥ 0,5, dan tidak ada pembobotan kelas. Standardisasi fitur serta pengisian σz yang hilang dipelajari hanya dari data latih pada lipatan terkait dan diterapkan ke data uji. Apabila parameter geometri perlu dipilih, pemilihan dilakukan pada validasi dalam dengan rata-rata IoU makro empat varian (M1–M4) berbobot sama untuk setiap kandidat; satu set parameter terpilih kemudian dipakai untuk semua varian pada lipatan luar. Regresi logistik tetap klasifikator utama. Model pohon keputusan (RF-M1–M4) masih dipertimbangkan sebagai pemeriksaan sensitivitas dan belum dibekukan; apabila dipakai, RF dievaluasi pada `V_eval` yang sama dan dilaporkan terpisah. Pembelajaran mendalam, fusi RGB, ambang adaptif, dan volume tidak dimasukkan sebagai fokus penelitian ini.

### B.5 2.9 Ablasi — pengganti
> Ablasi adalah pengujian dengan menambah atau menghapus komponen model untuk menilai kontribusi komponen. Penelitian ini memakai ablasi faktorial 2×2 atas dua kelompok informasi: geometri lokal lengkap (θ, κ, R) dan informasi temporal kedalaman (σz), di atas model dasar h.
>
> **Tabel 2.x Matriks model dan makna perbandingan**
>
> | Model | Fitur masukan | Peran |
> |---|---|---|
> | M1 | h | model dasar |
> | M2 | h, θ, κ, R | geometri lokal lengkap |
> | M3 | h, σz | model dasar + informasi temporal |
> | M4 | h, θ, κ, R, σz | geometri lokal lengkap + informasi temporal |
>
> Untuk skor Q pada himpunan lubang fisik yang sama, empat perbandingan berpasangan ditafsirkan sebagai berikut.
> - `Q(M2) − Q(M1)`: perubahan skor ketika geometri lokal ditambahkan pada model h; menjawab RQ1 tanpa informasi temporal.
> - `Q(M4) − Q(M3)`: perubahan skor ketika geometri lokal ditambahkan setelah h dan σz tersedia; menjawab RQ1 dengan informasi temporal.
> - `Q(M3) − Q(M1)`: perubahan skor ketika σz ditambahkan pada model h; menjawab RQ2 tanpa geometri lokal.
> - `Q(M4) − Q(M2)`: perubahan skor ketika σz ditambahkan setelah geometri lokal lengkap tersedia; menjawab RQ2 dengan geometri lokal.
> - `Q(M4) − Q(M1)`: ringkasan keseluruhan bila diperlukan; bukan atribusi sebab pada σz atau geometri lokal.
>
> Empat model tidak memisahkan kontribusi masing-masing θ, κ, dan R serta tidak menguji penghilangan h. Penghilangan satu fitur (leave-one-out) tidak dijadikan pertanyaan utama; bila dijalankan, statusnya analisis sekunder bersyarat karena kolinearitas antarf-fitur dapat membuat kontribusi satu fitur digantikan fitur lain. Baseline RANSAC dan ambang kedalaman dianalisis terpisah karena merupakan pipeline yang berbeda, bukan varian ablasi fitur.

### B.6 2.11 Penelitian Terdahulu — sintesis pengganti (bagian celah)
> Penelitian terdahulu telah memakai fitur geometri lokal dan kedalaman relatif untuk segmentasi atau analisis lubang pada point cloud. Studi-studi tersebut umumnya berfokus pada pemilihan fitur dan model, sedangkan bukti mengenai nilai tambah informasi temporal kedalaman per piksel setelah kedalaman relatif dan geometri lokal tersedia masih terbatas pada sumber yang diperiksa. Fu dkk. (2026) menyoroti disparitas yang tidak andal dan pemodelan ketidakpastian dalam fusi multimodal, namun tidak mengusulkan variasi temporal per piksel maupun pengujian pada OAK-D Lite. Karena itu, penelitian ini tidak menempatkan penghilangan satu fitur sebagai celah utama. Celah yang diuji adalah apakah informasi temporal kedalaman menambah informasi setelah h tersedia dan apakah geometri lokal tetap menambah informasi setelah h dan σz tersedia. Pernyataan "pertama" atau "belum pernah" tidak dipakai.

**Perubahan Tabel 2.1/2.2 (petunjuk, bukan angka):** tambahkan kolom "informasi temporal kedalaman" dan "pengujian pada stereo pasif/OAK-D Lite"; tandai sel studi yang hanya tersedia abstrak; jangan mengisi sel dengan klaim yang tidak terverifikasi.

---

## BAGIAN C — BAB III

### C.1 3.1 Garis Besar — kalimat terakhir pengganti
> Seluruh evaluasi utama dilakukan pada data OAK-D Lite yang direkam sendiri di lingkungan ITK dengan label anotasi manual; tidak ada evaluasi pada dataset eksternal. Analisis pendukung dibatasi pada letak kesalahan, estimasi kedalaman maksimum, dan uji derau sintetis pada data sendiri.

### C.2 3.3.3 Pra-pemrosesan dan Bidang Referensi — pengganti
> Dari rangkaian kedalaman terdaftar pada kamera statis, median kedalaman antarbingkai membentuk peta kedalaman yang dipakai untuk membangun point cloud dan menghitung fitur geometri. Secara terpisah, pembacaan kedalaman valid antarbingkai pada piksel yang sama dipakai untuk menghitung σz. Kedua jalur dicocokkan melalui indeks piksel; σz tidak dihitung dari peta median.
>
> **Bidang referensi.** Penelitian menggunakan bidang referensi B2 periferal tetap dengan dua iterasi refit global, mengikuti implementasi pilot. Grid kedalaman berukuran 1280 × 720. Kotak tengah B2 adalah `[400, 880, 210, 510]` untuk batas `x` dan `y`; batas koordinat diperlakukan inklusif pada kedua ujung. Kandidat estimasi awal adalah titik valid di luar B2. SOR dan voxel hanya diterapkan pada cabang estimasi bidang (cloud kandidat), tidak pada domain segmentasi. RANSAC menghasilkan bidang awal, yang orientasinya diarahkan ke kamera. Refit global kemudian memakai seluruh titik valid dengan `|residu| < 5 mm` terhadap bidang iterasi berjalan, sebanyak dua iterasi. B2 tidak membatasi domain segmentasi; seluruh model memakai bidang referensi yang sama. Bidang tidak dipilih berdasarkan label acuan atau skor sesi uji, dan metode bidang tidak diganti otomatis per sesi. Kegagalan estimasi bidang dan dukungan periferal dicatat.
>
> **Asumsi akuisisi.** Diasumsikan lubang terpusat dan jalan utuh di sekitarnya mencakup sedikitnya 50% piksel valid. Pemeriksaan asumsi ini tidak boleh bergantung pada hasil model atau skor uji. Ambang 50% adalah keputusan operasional penelitian, bukan standar universal atau nilai optimal tanpa bukti.
>
> **Domain evaluasi dan imputasi.** `V_depth` adalah himpunan titik yang memenuhi validitas kedalaman, margin, dan rentang kedalaman sesuai protokol penelitian. `V_eval` adalah titik dalam `V_depth` dengan `h, θ, κ, R` tersedia dan finite. `V_eval` digunakan identik untuk baseline, M1–M4, dan RF apabila dipakai sebagai pemeriksaan sensitivitas. Tidak dilakukan imputasi kedalaman mentah maupun fitur geometri lokal; titik dengan fitur lokal tidak valid dikeluarkan konsisten dari semua konfigurasi. Titik dengan `σz` hilang karena dukungan `n_i < max(3, ceil(T/2))` tetap dipertahankan; hanya `σz` yang diisi median `σz` teramati dari sampel latih fold terkait, sebelum standardisasi. Statistik imputasi dan standardisasi dihitung ulang pada setiap fold latih, termasuk fold dalam. Tidak ada imputasi untuk seluruh sesi yang kehilangan data temporal. Cakupan `V_depth`, `V_eval`, dan proporsi imputasi dilaporkan per sesi, termasuk di dalam dan di luar anotasi. Perubahan ukuran jendela harus disertai pemeriksaan agar perbandingan skor tidak dilakukan pada cakupan titik yang tidak sebanding. Perilaku implementasi ketika fitur lokal hilang diverifikasi sebelum eksperimen utama.

### C.3 3.3.4 Fitur — tabel masukan
> | Simbol | Arti | Satuan | Jalur | Dipakai model |
> |---|---|---|---|---|
> | h | kedalaman relatif terhadap bidang jalan | mm | median → point cloud | M1–M4 |
> | θ | sudut normal lokal terhadap normal bidang | rad/derajat (tetapkan) | median → point cloud | M2, M4 |
> | κ | kelengkungan dari rasio nilai eigen | tak berdimensi | median → point cloud | M2, M4 |
> | R | RMS residu lokal | mm | median → point cloud | M2, M4 |
> | σz | simpangan baku populasi kedalaman valid antarbingkai per piksel | mm | rangkaian bingkai | M3, M4 |
>
> σz bukan fitur geometri lokal. Kelima besaran tidak disebut "lima fitur geometri lokal". σz dihitung dari rangkaian antarbingkai (sumber `depth_frames.npy`/stack asli; valid finite & `z>0`; dukungan `max(3, ceil(T/2))`; ddof=0; mm; floating point; terhadap rata-rata bacaan valid; tanpa pembagian akar T), sedangkan h, θ, κ, R berasal dari peta median/point cloud.

### C.4 3.3.5 Regresi Logistik dan Label — tambahan operasional
> Semua varian memakai regresi logistik linear tanpa interaksi, L2 0,01, intersep bebas penalti, ambang P ≥ 0,5, dan tanpa bobot kelas. Semua varian memakai himpunan evaluasi `V_eval` yang sama dan, pada setiap lipatan, indeks sampel latih yang sama. Imputasi σz dilakukan sebelum standardisasi; keduanya dipelajari hanya dari sampel latih lipatan tersebut, termasuk pada validasi dalam. Regresi logistik tetap klasifikator utama; RF-M1–M4 masih dipertimbangkan sebagai pemeriksaan sensitivitas pada `V_eval` yang sama dan dilaporkan terpisah.

### C.5 3.3.6 Label Acuan per Titik — kalimat tambahan
> Data pilot pengembangan dipisahkan dari data yang direncanakan untuk uji utama. Uji keterulangan pada 3–5 lubang fisik terpisah di luar sampel utama dapat dilakukan bila masih relevan dan tidak menambah jumlah sampel independen. Target data utama adalah 20–30 lubang fisik, dengan angka perencanaan awal 10 hanya sebagai batas perencanaan, bukan jaminan daya uji. Draf anotasi AI yang ada pada catatan pilot hanya dipakai untuk sensitivitas historis dan bukan label acuan. Satuan analisis independen adalah lubang fisik; seluruh rekaman dari lubang yang sama menjadi satu kelompok.

### C.6 3.3.7 Rancangan Eksperimen — pengganti
> Rancangan utama memakai nested leave-one-hole-out: setiap lipatan luar menyisihkan seluruh rekaman satu lubang fisik dari pelatihan dan penyetelan, termasuk validasi dalam. Pilot A3 memakai leave-one-session-out untuk regresi logistik dan tidak boleh disebut nested per lubang fisik. Untuk perencanaan ukuran sampel, selisih berpasangan dihitung pada lubang fisik yang sama dengan skor Q. Rujukan perencanaan utama adalah M4−M2 untuk tujuan temporal dan M2−M1 untuk tujuan geometri; parameter daya uji memakai `δ` (selisih minimal yang dianggap relevan) dan `s_d` (simpangan baku selisih berpasangan) dari unit fisik terverifikasi. Daya uji tidak boleh diklaim dari sesi pilot yang tumpang tindih.

### C.7 3.3.8 Model, Baseline, dan Ablasi — pengganti inti
> **Tabel 3.1 (pengganti) Konfigurasi model**
>
> | Kode | Model | Fitur | Keterangan |
> |---|---|---|---|
> | M1 | LR dasar | h | setara susunan fitur A lama |
> | M2 | LR geometri lengkap | h, θ, κ, R | setara susunan fitur D lama |
> | M3 | LR dasar + temporal | h, σz | informasi temporal |
> | M4 | LR geometri + temporal | h, θ, κ, R, σz | konfigurasi lengkap |
> | B | Baseline | RANSAC + ambang kedalaman | pipeline terpisah, ambang dipilih dari data latih saja |
>
> Tidak ada baris E4. Tidak ada konfigurasi "tanpa fitur" atau varian LOO dalam tabel utama. Regresi logistik adalah klasifikator utama; RF-M1–M4 tidak masuk tabel utama dan hanya dapat dilaporkan sebagai pemeriksaan sensitivitas terpisah bila statusnya dibekukan.
>
> **Pemilihan parameter bersama.** Bila parameter geometri perlu dipilih pada validasi dalam, kriteria setiap kandidat adalah rata-rata IoU makro empat varian (M1–M4) dengan bobot sama. Satu set parameter terpilih dipakai untuk semua varian pada lipatan luar tersebut. Ambang baseline dipilih terpisah hanya dari data latih lipatan terkait. Selisih antara LR dan baseline tidak ditafsirkan sebagai efek fitur karena keduanya pipelines berbeda.
>
> **Validasi.** Nested leave-one-hole-out untuk rancangan utama; seluruh rekaman lubang fisik yang sama tetap dalam satu kelompok. Imputasi dan standardisasi dipelajari ulang di setiap pembagian pelatihan, termasuk validasi dalam. Pilot A3 memakai LOSO per sesi.

### C.8 3.3.9 Metrik Evaluasi — pengganti
> Evaluasi melaporkan IoU kelas lubang dan F1 per lubang serta makronya, presisi, recall, dan average precision (AP) pada `V_eval` yang sama. Cakupan `V_depth`, `V_eval`, dan proporsi imputasi σz per sesi (termasuk di dalam dan di luar anotasi) dilaporkan sebagai pemeriksaan kualitas evaluasi. Untuk setiap pasangan, dihitung selisih berpasangan pada lubang fisik yang sama: `M2−M1`, `M4−M3`, `M3−M1`, dan `M4−M2`, ditambah `M4−M1` sebagai ringkasan keseluruhan. Setiap selisih dilaporkan sebagai median, IQR, jumlah naik/seri/turun, dan interval kepercayaan bootstrap 95% eksploratif (resampling unit lubang) bila dipakai. Aturan kegagalan (misalnya lipatan tanpa prediksi positif atau data uji tidak lengkap) harus ditetapkan dan dilaporkan; penyebut efektif dicantumkan. Selisih kecil belum menunjukkan kesetaraan.

### C.9 3.3.10 Analisis Kesalahan dan Kedalaman Maksimum — pembuka pengganti
> Analisis ini bersifat pendukung dan tidak menjawab rumusan masalah baru. Analisis mencakup lokasi kesalahan (FP/FN tepi 2 dan 4 piksel serta nontepi), perubahan estimasi kedalaman maksimum dua masker pada bidang yang sama, dan pembandingan dengan pengukuran fisik hanya bila prosedurnya layak pada uji pendahuluan. Tidak ada estimasi volume atau penetapan tingkat keparahan.

### C.10 3.3.11 Ketahanan terhadap Derau Sintetis — pembatas
> Uji derau sintetis E3 tetap menjadi analisis pendukung pada data sendiri. Bila hanya satu peta median yang diberi derau, uji ini dibatasi pada M1 dan M2; M3 dan M4 membutuhkan protokol rangkaian bingkai dan tidak diklaim teruji oleh E3. Pratinjau GUI tidak menggantikan evaluasi multibingkai yang tersimpan.

### C.11 3.3.12 Antarmuka Pemrosesan (nomor baru; menggantikan 3.3.13)
> Bagian 3.3.12 lama "Validasi tambahan pada dataset eksternal" dihapus beserta tiga paragrafnya. Isi 3.3.13 lama dipertahankan dan bernomor 3.3.12; perbarui daftar isi dan semua rujukan silang.

### C.12 3.4 Variabel Penelitian — pengganti Tabel 3.2 (kerangka)
> | Jenis | Variabel | Definisi operasional |
> |---|---|---|
> | Bebas | h | kedalaman relatif terhadap bidang (mm) |
> | Bebas | θ | sudut normal lokal terhadap normal bidang |
> | Bebas | κ | kelengkungan dari rasio nilai eigen |
> | Bebas | R | RMS residu lokal (mm) |
> | Bebas | σz | simpangan baku populasi pembacaan kedalaman valid antarbingkai per piksel (mm) |
> | Terikat | IoU, F1 | skor segmentasi biner per titik per lubang dan makronya |
> | Kontrol | T, `V_depth`, `V_eval`, bidang referensi, ambang P≥0,5 | jumlah bingkai; domain kedalaman; domain evaluasi bersama; bidang B2 periferal + 2 refit global sama untuk semua model; ambang keputusan LR |

### C.13 3.5 Rencana Jadwal & Tabel 3.3 — petunjuk revisi
> Hapus baris kegiatan "evaluasi data eksternal/Fan/E4". Tambahkan kegiatan penurunan σz dan evaluasi pada data sendiri. Jangan mengisi tanggal atau status persetujuan yang belum ada; gunakan penanda `[tanggal]` dan `PENDING_DECISION`.

### C.14 Gambar 3.1, 3.3, 3.5, 3.6 — teks kotak/panah pengganti
- **Gambar 3.1 (diagram alir):** kotak "Rangkaian citra & kedalaman OAK-D Lite (T bingkai)"; dua panah: "Median antarbingkai → point cloud → bidang → h, θ, κ, R" dan "Bacaan valid antarbingkai per piksel → σz (mm, dukungan n_i ≥ max(3, ceil(T/2)))"; kotak "Indeks piksel → V_depth → V_eval"; kotak "M1–M4 + baseline terpisah (RF opsional sensitivitas)"; kotak "Nested leave-one-hole-out → IoU/F1 + 4 selisih berpasangan".
- **Gambar 3.3 (pra-pemrosesan):** tambahkan jalur kedua dari rangkaian kedalaman ke σz dan titik temu "indeks piksel"; kotak bidang "B2 periferal [400,880,210,510] inklusif → RANSAC → 2× refit global |residu|<5 mm pada seluruh titik valid; SOR+voxel hanya cabang bidang"; kotak domain "V_depth → V_eval"; hapus label "dataset eksternal".
- **Gambar 3.5 (skema ablasi):** ganti lima/tujuh kotak konfigurasi menjadi 2×2: sumbu horizontal "geometri lokal (θ, κ, R): tidak/ya"; sumbu vertikal "temporal σz: tidak/ya"; sel M1, M2, M3, M4; panah kontras: horizontal = RQ1 (M2−M1, M4−M3), vertikal = RQ2 (M3−M1, M4−M2); diagonal putus-putus = ringkasan M4−M1; blok terpisah = baseline RANSAC.
- **Gambar 3.6 (validasi):** label "Lipatan luar: 1 lubang fisik = 1 kelompok (semua rekaman)"; di dalam latih: "validasi dalam untuk pemilihan parameter (rata-rata IoU makro M1–M4 berbobot sama)"; kotak "Hanya σz hilang diimputasi median σz teramati latih lipatan, sebelum standardisasi; ulang tiap fold latih termasuk dalam"; catatan kaki "pilot A3: LOSO per sesi, bukan nested per lubang; V_eval identik semua model".

### C.15 Contoh tabel hasil tanpa angka rekaan
> **Tabel 4.x (contoh format, isi berupa simbol)**
>
> | Pasangan | Makna | Q lubang 1 | … | Q lubang N | Median selisih | IQR | Naik/Seri/Turun | CI bootstrap 95% |
> |---|---|---|---|---|---|---|---|---|
> | M2−M1 | RQ1: geometri tanpa temporal | `[Q]` | `[Q]` | `[Q]` | `[……]` pp | `[……]` | `[…/…/…]` | `[……, ……]` pp |
> | M4−M3 | RQ1: geometri setelah h,σz | … | | | | | | |
> | M3−M1 | RQ2: temporal tanpa geometri | … | | | | | | |
> | M4−M2 | RQ2: temporal setelah geometri | … | | | | | | |
> | M4−M1 | ringkasan keseluruhan (bukan atribusi) | … | | | | | | |
>
> Tabel skor dasar: baris = model (M1–M4, baseline), kolom = IoU, F1, presisi, recall, AP per lubang dan makro, dengan satuan persen dan penyebut efektif. Tidak ada angka sebelum hasil utama tersedia.
>
> **Tabel 4.y (contoh format pemeriksaan cakupan & bidang, tanpa angka rekaan)**
>
> | Sesi | Lubang fisik | T | V_depth (px / %) | V_eval (px / %) | Imputasi σz di dalam anotasi | Imputasi σz di luar anotasi | Dukungan periferal (%) | Status estimasi bidang |
> |---|---|---|---|---|---|---|---|---|
> | `[sesi]` | `[ID]` | `[… ]` | `[… ]` | `[… ]` | `[… ]` | `[… ]` | `[… ]` | `[ok/gagal/alasan]` |
>
> **Tabel 4.z (opsional, hanya bila RF dipakai sebagai pemeriksaan sensitivitas):** skor RF-M1–M4 pada `V_eval` dan fold yang sama, dilaporkan terpisah dari tabel utama LR; bukan pengganti hasil utama dan tidak mengubah RQ.

### C.16 Matriks akhir gap → RQ → tujuan → masukan → selisih → unit → tabel Bab IV → batas Bab V

| Gap | RQ | Tujuan | Masukan yang dibandingkan | Selisih skor | Unit evaluasi | Lokasi tabel Bab IV | Batas kesimpulan Bab V |
|---|---|---|---|---|---|---|---|
| Bukti kontribusi gabungan geometri lokal belum terpisah dari informasi temporal | RQ1 | Tujuan 1 | (h+θ,κ,R) vs h; (h+θ,κ,R+σz) vs (h+σz) | M2−M1; M4−M3 | Lubang fisik yang sama; titik `V_eval` sama | Tabel 4.x skor per model; 4.y selisih berpasangan | Tidak memisahkan θ/κ/R; tidak menguji penghilangan h; terbatas ITK/OAK-D Lite |
| Bukti nilai tambah σz setelah h dan geometri lokal tersedia | RQ2 | Tujuan 2 | (h+σz) vs h; (h+σz+θ,κ,R) vs (h+θ,κ,R) | M3−M1; M4−M2 | Lubang fisik yang sama; titik `V_eval` sama | Tabel 4.x; 4.y | σz bukan galat sensor; tidak klaim lintas perangkat; pilot bukan hasil utama |

Checklist sisa istilah lama saat penyuntingan akhir: "lima fitur geometri lokal", "tujuh konfigurasi", "A–D", "leave-one-out" sebagai RQ utama, "E4", "Fan" sebagai validasi eksternal, "transfer", "LODO", "validasi dataset eksternal", "3.3.12 lama" (harusnya antarmuka), "3.3.13", "pertama/belum pernah", "σz = galat/akurasi/probabilitas". Pada abstrak dua bahasa, gambar, tabel, daftar notasi, dan daftar isi.
