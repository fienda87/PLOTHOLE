"""Uji bias aturan sel kosong pada grid integration.

Membandingkan tiga aturan pada raster yang sama:
  R1 exclude      - hanya sel berdata dihitung
  R2 nearest fill - salin utuh dari sel berdata terdekat (default pipeline)
  R3 linear fill  - interpolasi linear pada pusat sel berdata (pembanding)

Pertanyaan yang diuji (bukan diasumsikan):
  1. Apakah nearest-fill bias? Berapa besar, ke arah mana?
  2. Bagaimana bias berubah terhadap coverage (sel berdata)?
  3. Apa yang terjadi bila data hilang separuh (simulasi oklusi/shadow)?
  4. Apakah 'exclude' benar-benar under-estimasi?
  5. Apakah interpolasi linear lebih baik daripada nearest fill?

Ground truth: kedalaman analitik tutup bola disampel di pusat sel grid yang sama,
jadi tidak ada asumsi "volume analitik = volume raster".
Output: data/fill_test.csv
"""
from __future__ import annotations

import csv
import os

import numpy as np

import pothole as P

A, H = 0.05, 0.04
V_ANALYTIC, R = P.spheroidal_cap(A, H)


def analytic_depth(x, y):
    """Kedalaman positif (m) permukaan tutup bola pada radius r; 0 di luar lubang."""
    r = np.hypot(x, y)
    z = np.zeros_like(r)
    m = r <= A
    z[m] = np.sqrt(R * R - r[m] ** 2) - (R - H)
    return np.clip(z, 0.0, None)


def run(cell, voxel, missing=None, seed=0):
    pts = P.synth_pothole(a=A, h=H, noise=0.001, seed=seed)
    if missing is not None:
        pts = pts[~missing(pts)]
    p = {**P.DEFAULTS, "cell": cell, "voxel": voxel}
    q = P.preprocess(pts, p["voxel"], p["sor_k"], p["sor_std"])
    plane, _, _ = P.fit_reference_plane(q, p["ransac_thresh"], p["t_hole"], p["ring_max_factor"])
    field, occ, centers, _, _ = P.raster_depth(q, plane, cell)
    roi = P.hole_roi(field, p["t_hole"])
    if roi.sum() < 5:
        return None
    uv = centers[:, :, :2]                     # bidang ≈ z=0 pada data sintetis
    true_d = analytic_depth(uv[:, :, 0], uv[:, :, 1]).reshape(field.shape)

    v_fill = float(np.where(roi, np.clip(field, 0, None), 0).sum() * cell ** 2)
    v_excl = float(np.where(roi & occ, np.clip(field, 0, None), 0).sum() * cell ** 2)
    v_true = float(np.where(roi, true_d, 0).sum() * cell ** 2)

    lin = P.fill_linear(field, occ)
    lin_ok = roi & np.isfinite(lin)
    v_lin = float(np.where(lin_ok, np.clip(lin, 0, None), 0).sum() * cell ** 2)

    empty = roi & ~occ
    fill_bias = float((np.clip(field, 0, None) - true_d)[empty].mean()) if empty.any() else 0.0
    lin_bias = (float((np.clip(lin, 0, None) - true_d)[empty & np.isfinite(lin)].mean())
                if (empty & np.isfinite(lin)).any() else 0.0)
    return dict(cell=cell, voxel=voxel, coverage=float(occ[roi].mean()),
                coverage_lin=float(lin_ok.sum() / max(roi.sum(), 1)),
                v_true_raster=v_true, v_fill=v_fill, v_excl=v_excl, v_lin=v_lin,
                err_fill=(v_fill - v_true) / v_true,
                err_excl=(v_excl - v_true) / v_true,
                err_lin=(v_lin - v_true) / v_true,
                fill_cell_bias_mm=fill_bias * 1e3,
                lin_cell_bias_mm=lin_bias * 1e3,
                roi_cells=int(roi.sum()))


def main():
    rows = []
    for voxel in (0.002, 0.005, 0.010):
        for cell in (0.001, 0.002, 0.005, 0.010):
            for tag, miss in (("full", None),
                              ("half_missing", lambda p: p[:, 0] < 0),
                              ("center_missing", lambda p: np.hypot(p[:, 0], p[:, 1]) < 0.02)):
                r = run(cell, voxel, miss)
                if r:
                    r["condition"] = tag
                    rows.append(r)
    keys = ["condition", "voxel", "cell", "coverage", "coverage_lin", "v_true_raster",
            "v_fill", "v_excl", "v_lin", "err_fill", "err_excl", "err_lin",
            "fill_cell_bias_mm", "lin_cell_bias_mm", "roi_cells"]
    os.makedirs("data", exist_ok=True)
    with open("data/fill_test.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)

    print(f"{'kondisi':<15}{'voxel':>7}{'cell':>7}{'cov':>7}{'R1(R2)':>10}{'R3(lin)':>10}")
    print(f"{'':<15}{'':>7}{'':>7}{'':>7}{'err':>10}{'err':>10}")
    for r in rows:
        print(f"{r['condition']:<15}{r['voxel']*1e3:>6.0f} {r['cell']*1e3:>6.0f}"
              f"{r['coverage']*100:>6.0f}%{r['err_excl']*100:>9.1f}%{r['err_lin']*100:>9.1f}%")
    for tag in ("err_fill", "err_excl", "err_lin"):
        vals = [abs(r[tag]) for r in rows]
        print(f"{tag:<9} maks {max(vals)*100:6.2f}%  median {np.median(vals)*100:6.2f}%")
    print(f"\nvolume analitik = {V_ANALYTIC*1e6:.1f} cm3; baris -> data/fill_test.csv")
    return rows


if __name__ == "__main__":
    main()