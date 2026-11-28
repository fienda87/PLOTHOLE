# Prediksi pra-registrasi — uji bentuk pada σ = 0

Ditulis **sebelum** `shape_test.py` dijalankan. Tanggal: 2026-11-28.
Alasan: hasil σ=0 tutup bola sudah terbuka, jadi tidak bisa dipra-registrasi. Uji ini
menggantinya: bentuk berbeda, prediksi ditulis dulu, hasil dibandingkan apa adanya.

## Konfigurasi

B0: voxel 2 mm · cell 2 mm · τ 5 mm · R2 · ring 3D · SOR k=20 std=2.
Bentuk: **silinder berdinding tegak, dasar rata**, radius 50 mm, kedalaman 10 / 20 / 40 mm.
Noise σ = 0 dan σ = 2 mm. 5 seed (σ=0: seed hanya mengubah sampling titik).

## Prediksi (model kolom, V = Σ d·c² pada ROI `d̄_sel > t_hole`)

Fraksi volume hilang ≈ `(t_hole/h)²` untuk profil parabola; untuk **dasar rata** hampir
seluruh dasar punya `d = h > t_hole`, jadi yang hilang hanya cincin sel tepi yang
rata-ratanya terpotong.

| Kasus | Prediksi error volume | Alasan |
|---|---|---|
| silinder h=10, t_hole=5 | **−4% … +1%** | dasar rata 10 mm > 5 mm; hanya cincin tepi |
| silinder h=20, t_hole=5 | **−2% … +1%** | cincin tepi relatif lebih kecil |
| silinder h=40, t_hole=5 | **−1% … +1%** | idem |
| silinder h=10, t_hole=8 | **−7% … −3%** | cincin tepi melebar, dasar masih > 8 |
| tutup bola h=10, t_hole=5 (kontrol, sudah diketahui) | −26% ± 5% | `(5/10)²` = 25% |

## Kriteria falsifikasi

- Jika silinder h=10 (t_hole=5) memberi error **< −10%**, maka klaim "bias pemotongan
  bergantung bentuk dan besarnya `(t_hole/h)²`" **salah**, dan penyebab −26% pada tutup
  bola belum terjelaskan.
- Jika silinder h=10 memberi error **> +5%**, ada mekanisme pembesaran ROI yang tidak
  saya modelkan.
- Jika silinder h=10, t_hole=8 memberi error **lebih kecil** dari t_hole=5, model cincin
  tepi salah arah.

## Yang tidak diuji di sini

Oklusi dinding (tidak ada ray-casting), noise berkorelasi, tekstur. Prediksi ini hanya
tentang geometri + ambang.
