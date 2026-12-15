# arsip

Eksperimen awal (B0, E1) dan uji bias. Kode di sini **tidak dipakai** untuk Bab III/IV
yang aktif. Disimpan sebagai bukti angka pada tabel lama.

Jalankan dari root repo (bukan dari dalam `arsip/`), karena skrip membaca `data/`
dan mengimpor `pothole.py` di root:

```powershell
python -m arsip.fill_test         # 36 kombinasi R1/R2/R3 -> data/fill_test.csv
python -m arsip.repro_all         # regresi hash seluruh baris tabel
python -m arsip.shape_test        # uji bentuk pada sigma = 0
python -m arsip.e1_extended       # noise sweep + geometri di luar tutup bola
```

`repro_all.py` dan `repro_check.py` mengimpor `fill_test` (sesama folder) dan sudah
memasang `sys.path` sendiri, jadi keduanya juga bisa dijalankan langsung:

```powershell
python arsip\repro_check.py
```

`pipeline_colab.ipynb` adalah notebook eksperimen lama, tidak dijalankan ulang.
