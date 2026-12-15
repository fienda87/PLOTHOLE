"""Pemeriksa lintas-run E2: sigma harus naik monoton terhadap jarak.

Satu run tidak bisa mendeteksi dirinya rusak (drift 14 mm pada sigma 4,9 mm
tidak bisa dibedakan dari drift 15 mm pada sigma 5,4 mm). Yang membedakan
hanya perbandingan antar-run. Karena itu pemeriksaan dipisah dari `capture.py`.

Jalankan: python e2_check.py data/run1 data/run2 ...
          (urut jarak bebas; skrip mengurutkan sendiri dari z terukur)
"""
import json
import os
import sys

import numpy as np

FX = 981.8876342773438
BASELINE_MM = 75.0
SIGMA_D_MIN, SIGMA_D_MAX = 0.25, 1.5   # px, batas derau disparitas yang masuk akal


def load(folder):
    frames = np.load(os.path.join(folder, "depth_frames.npy")).astype(np.float32)
    frames[frames == 0] = np.nan
    n, h, w = frames.shape
    cy, cx = h // 2, w // 2
    s = min(120, h // 4, w // 4)
    central = frames[:, cy - s:cy + s, cx - s:cx + s]
    med = np.nanmedian(central, axis=0)
    ok = ~np.isnan(med)
    z = float(np.nanmedian(med[ok]))
    sigma = float(np.nanmedian(np.nanstd(central, axis=0)[ok]))
    sigma_d = sigma * FX * BASELINE_MM / (z * z)
    return dict(folder=folder, z=z, sigma=sigma, sigma_d=sigma_d)


def main(folders):
    rows = [load(f) for f in folders]
    rows.sort(key=lambda r: r["z"])
    print(f"{'folder':<40}{'z_mm':>8}{'sigma_mm':>10}{'sigma_d_px':>12}")
    for r in rows:
        print(f"{r['folder']:<40}{r['z']:>8.0f}{r['sigma']:>10.2f}{r['sigma_d']:>12.3f}")

    problems = []
    for a, b in zip(rows, rows[1:]):
        if b["sigma"] <= a["sigma"]:
            problems.append(
                f"sigma tidak naik: {a['folder']} ({a['sigma']:.2f}) -> "
                f"{b['folder']} ({b['sigma']:.2f})")
    for r in rows:
        if not SIGMA_D_MIN <= r["sigma_d"] <= SIGMA_D_MAX:
            problems.append(
                f"derau disparitas {r['sigma_d']:.3f} px di luar "
                f"[{SIGMA_D_MIN}, {SIGMA_D_MAX}]: {r['folder']}")

    print()
    if problems:
        for p in problems:
            print("GAGAL:", p)
        return 1
    print(f"LOLOS: {len(rows)} run, sigma naik monoton, derau disparitas konsisten")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
