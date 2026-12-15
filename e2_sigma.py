"""E2: sigma_eff per ukuran sel dari depth_frames tersimpan.

sigma_eff(cell) = std antar-frame dari rata-rata depth dalam sel p x p piksel.
cell_mm = p * z / f  (z = median depth, f = fx intrinsik).

Jalankan: python e2_sigma.py data/datar_0p5 data/datar_0p7 data/lubang_uji
"""
import json
import os
import sys

import numpy as np

PIXELS = [1, 2, 4, 8, 16, 32]


def sigma_cells(folder):
    frames = np.load(os.path.join(folder, "depth_frames.npy")).astype(np.float32)
    frames[frames == 0] = np.nan
    K = np.load(os.path.join(folder, "K.npy"))
    f = float(K[0, 0])
    z = float(np.nanmedian(frames)) / 1000.0  # meter
    N, H, W = frames.shape
    rows = []
    for p in PIXELS:
        bh, bw = H // p, W // p
        crop = frames[:, : bh * p, : bw * p]
        blocks = crop.reshape(N, bh, p, bw, p).transpose(0, 1, 3, 2, 4).reshape(N, bh, bw, p * p)
        cell_mean = np.nanmean(blocks, axis=-1)          # (N, bh, bw)
        sigma = np.nanstd(cell_mean, axis=0)             # (bh, bw) mm
        s = float(np.nanmedian(sigma))
        cell_mm = p * z / f * 1000.0
        rows.append((p, round(cell_mm, 2), round(s, 3)))
    return z, rows


def main():
    for folder in sys.argv[1:]:
        z, rows = sigma_cells(folder)
        print(f"\n== {folder}  (z={z*1000:.1f} mm) ==")
        print("  sel_px  cell_mm   sigma_eff_mm")
        for p, cell_mm, s in rows:
            print(f"  {p:>4}   {cell_mm:>7}   {s:>8}")


if __name__ == "__main__":
    main()
