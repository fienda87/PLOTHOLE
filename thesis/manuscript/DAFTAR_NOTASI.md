# Daftar Notasi

| Notasi | Keterangan | Satuan |
| :---: | :---- | :---- |
| h | Kedalaman relatif titik terhadap bidang referensi | mm |
| d | Disparitas antarcitra stereo | piksel |
| δd | Galat disparitas stereo | piksel |
| fs | Panjang fokus citra stereo internal (640 × 480 piksel) | piksel |
| f | Panjang fokus grid kedalaman (fx \= fy \= f) | piksel |
| B | Basis stereo (jarak antarlensa) | m |
| z | Kedalaman titik sepanjang sumbu optik kamera (persamaan stereo) | m |
| K | Matriks intrinsik kamera (fx, fy, cx, cy) | piksel |
| cx | Koordinat pusat citra pada sumbu horizontal | piksel |
| cy | Koordinat pusat citra pada sumbu vertikal | piksel |
| n | Vektor normal bidang referensi | – |
| d₀ | Parameter offset bidang referensi | m |
| p | Titik pada bidang referensi | – |
| pᵢ | Titik yang diukur | – |
| O | Posisi kamera | m |
| θ | Sudut antara normal lokal dan normal bidang referensi | derajat |
| κ | Kelengkungan permukaan lokal | – |
| λ₀ | Eigenvalue terkecil matriks kovarians tetangga | m² |
| R | Kekasaran permukaan lokal (RMS residu), dilaporkan dalam milimeter | mm |
| Nᵢ | Himpunan titik tetangga titik i | – |
| k | Jumlah titik tetangga dalam jendela | – |
| IoU | Intersection over Union | – |
| s | Ukuran jendela tetangga pada grid kedalaman | piksel |
| λ | Eigenvalue matriks kovarians tetangga | m² |
| b | Bias (intersep) model regresi logistik | – |
| w | Vektor bobot fitur model regresi logistik | – |
| α | Koefisien penalti regularisasi L2 | – |
| TP | Jumlah titik benar positif | titik |
| FP | Jumlah titik salah positif | titik |
| FN | Jumlah titik salah negatif | titik |
| TN | Jumlah titik benar negatif | titik |
| Pᵢ | Peluang prediksi kelas lubang | – |
| m | Jumlah titik pada fungsi kerugian | titik |
| V | Himpunan titik yang memenuhi syarat evaluasi; pada penelitian ini V dipakai sebagai V\_eval | – |
| V\_depth | Himpunan titik yang memenuhi validitas kedalaman, margin, dan rentang kedalaman | – |
| V\_eval | Titik dalam V\_depth dengan h, θ, κ, dan R tersedia serta finite | – |
| M | Masker titik lubang | – |
| *H*pred | Kedalaman maksimum dari masker prediksi | mm |
| *H*acuan | Kedalaman maksimum dari masker acuan | mm |
| *H*fisik | Pembanding kedalaman dari pengukuran manual | mm |
| *Δ*mask | Selisih *H*pred terhadap *H*acuan | mm |
| *Δ*ref | Selisih *H*acuan terhadap *H*fisik | mm |
| *Δ*total | Selisih *H*pred terhadap *H*fisik | mm |
| xᵢ | Vektor fitur titik i | – |
| σ | Fungsi sigmoid | – |
| a₁, a₂, a₃ | Koefisien bidang regresi lokal | – |
| t\_hole | Ambang kedalaman pada baseline RANSAC | mm |
| s\_d | Simpangan baku selisih metrik berpasangan | – |
| δ | Margin manfaat minimum | – |
| N | Jumlah lubang fisik sebagai sampel independen | lubang |
| σ-spasial | Simpangan residu kedalaman pada satu bingkai atau sesi | mm |
| σ-drift | Simpangan baku pergeseran posisi pusat antarbingkai | mm |
| T | Jumlah bingkai terdaftar dalam satu sesi | bingkai |
| nᵢ | Jumlah pembacaan kedalaman valid pada piksel i | – |
| zᵢ,ₖ | Kedalaman pembacaan ke-k pada piksel i (variasi temporal) | mm |
| z̄ᵢ | Rata-rata pembacaan kedalaman valid pada piksel i (variasi temporal) | mm |
| σz | Simpangan baku populasi kedalaman valid antarbingkai pada piksel i | mm |
