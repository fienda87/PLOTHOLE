"""Diameter tetap, kedalaman divariasikan: mengisolasi pengaruh h = V/A.

Baseline disamakan lintas geometri: voxel 2 mm, cell 2 mm, t_hole 2 mm, tau 5 mm.
(voxel 5 mm vs kedalaman 10 mm adalah ketidakcocokan parameter, bukan efek noise.)
5 seed per sel. Output: data/depth_sweep.json
"""
from __future__ import annotations

import json
import os

import numpy as np

import pothole as P

A = 0.075           # diameter tetap 150 mm
CELL = 0.002
VOXEL = 0.002
T_HOLE = 0.002


def cap_pts(a, h, noise, seed, noise_mode="z2", z0=0.7):
    rng = np.random.default_rng(seed)
    _, R = P.spheroidal_cap(a, h)
    n = 12000
    r = a * np.sqrt(rng.random(n))
    th = rng.random(n) * 2 * np.pi
    x, y = r * np.cos(th), r * np.sin(th)
    z = -(np.sqrt(R * R - r * r) - (R - h))
    bowl = np.column_stack([x, y, z])
    ext = max(0.35, 4 * a)
    xy = rng.uniform(-ext, ext, (60000, 2))
    xy = xy[np.hypot(xy[:, 0], xy[:, 1]) > a]
    road = np.column_stack([xy, np.zeros(len(xy))])
    pts = np.vstack([road, bowl])
    return P.add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=(0, 0, z0), z0=z0)


def run(pts):
    q = P.preprocess(pts, VOXEL, 20, 2.0)
    plane, _, _ = P.fit_reference_plane(q, 0.005, T_HOLE, 3.0)
    field, occ, _, _, _ = P.raster_depth(q, plane, CELL)
    roi = P.hole_roi(field, T_HOLE)
    if roi.sum() < 5:
        return None
    vol = float(np.where(roi, np.clip(field, 0, None), 0).sum() * CELL ** 2)
    return vol, float(occ[roi].mean())


def main():
    out = []
    print(f"{'h (mm)':>7}{'hbar':>7}{'noise':>7}{'err mean':>10}{'sd':>7}{'gagal':>7}{'cov':>6}")
    for h_mm in (40, 20, 10):
        h = h_mm / 1e3
        v_true = P.spheroidal_cap(A, h)[0]
        hbar = v_true / (np.pi * A * A) * 1e3
        for noise_mm in (1, 2, 5, 10):
            errs, covs, fail = [], [], 0
            for seed in range(5):
                r = run(cap_pts(A, h, noise_mm / 1e3, seed))
                if r is None:
                    fail += 1
                    continue
                errs.append((r[0] - v_true) / v_true)
                covs.append(r[1])
            e = np.array(errs) if errs else np.array([np.nan])
            rec = dict(h_mm=h_mm, hbar_mm=hbar, noise_mm=noise_mm,
                       v_true_cm3=v_true * 1e6, n_ok=len(errs), n_fail=fail,
                       err_mean=float(np.nanmean(e)), err_sd=float(np.nanstd(e, ddof=1)) if len(e) > 1 else None,
                       err_each=[float(x) for x in errs],
                       cov_mean=float(np.mean(covs)) if covs else None)
            out.append(rec)
            sd = f"{rec['err_sd']*100:.1f}" if rec["err_sd"] is not None else "-"
            print(f"{h_mm:>7}{hbar:>7.1f}{noise_mm:>7}{rec['err_mean']*100:>9.1f}%{sd:>7}"
                  f"{fail:>7}{rec['cov_mean']*100 if covs else float('nan'):>5.0f}%")
    os.makedirs("data", exist_ok=True)
    with open("data/depth_sweep.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("\n-> data/depth_sweep.json")


if __name__ == "__main__":
    main()
