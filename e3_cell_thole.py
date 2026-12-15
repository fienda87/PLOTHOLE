"""E3a: sensitivitas cell x t_hole pada lubang sintetis (GT analitik).

Lubang = tutup bola a=50 mm, h=40 mm -> V_true = 190.6 cm3, noise 1 mm.
Grid: cell {2,5,10,20} mm x t_hole {2,3,5,8,10,15} mm.
Output: data/e3_cell_thole.csv + matriks galat volume.

Jalankan: python e3_cell_thole.py
"""
import csv
import os

import numpy as np

from pothole import measure, spheroidal_cap, synth_pothole

CAM = (0.0, 0.0, 1.5)
CELLS = [0.002, 0.005, 0.010, 0.020]
THOLES = [0.002, 0.003, 0.005, 0.008, 0.010, 0.015]


def main():
    pts = synth_pothole()  # default: a=0.05, h=0.04, noise=1 mm, seed=0
    v_true, _ = spheroidal_cap(0.05, 0.04)
    rows = []
    grid = np.full((len(CELLS), len(THOLES)), np.nan)

    for i, c in enumerate(CELLS):
        for j, t in enumerate(THOLES):
            try:
                r = measure(pts, cell=c, t_hole=t, view_origin=CAM)
                err = (r.volume - v_true) / v_true
                grid[i, j] = err * 100
                rows.append(dict(cell_mm=c * 1000, thole_mm=t * 1000,
                                 vol_cm3=r.volume * 1e6, err_pct=err * 100,
                                 coverage=r.coverage, roi_cells=r.n_cells_hole,
                                 status="ok"))
            except RuntimeError as e:
                rows.append(dict(cell_mm=c * 1000, thole_mm=t * 1000,
                                 vol_cm3=np.nan, err_pct=np.nan,
                                 coverage=np.nan, roi_cells=np.nan, status=str(e)))

    os.makedirs("data", exist_ok=True)
    with open("data/e3_cell_thole.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    print(f"V_true = {v_true*1e6:.1f} cm3, noise 1 mm, N titik = {len(pts)}")
    print("Galat volume % (baris=cell mm, kolom=t_hole mm)")
    print("cell\\t " + " ".join(f"{t*1000:>7.0f}" for t in THOLES))
    for i, c in enumerate(CELLS):
        print(f"{c*1000:>5.0f} " + " ".join(
            ("   gagal" if np.isnan(x) else f"{x:>+7.1f}") for x in grid[i]))
    print("\n-> data/e3_cell_thole.csv")


if __name__ == "__main__":
    main()
