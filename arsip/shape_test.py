"""Uji bentuk pada sigma = 0 (silinder dasar rata vs tutup bola).

Prediksi ditulis lebih dulu di predictions/2026-11-28-sigma0-shapes.md.
Konfigurasi B0: voxel 2 mm, cell 2 mm, tau 5 mm, R2, ring 3D.
Output: data/shape_test.json
"""
from __future__ import annotations

import json
import os

import numpy as np

import pothole as P

CELL = 0.002
VOXEL = 0.002
TAU = 0.005
R = 0.050


def cylinder_pts(radius, h, noise, seed):
    rng = np.random.default_rng(seed)
    n_floor, n_wall, n_road = 12000, 4000, 50000
    r = radius * np.sqrt(rng.random(n_floor))
    th = rng.random(n_floor) * 2 * np.pi
    floor = np.column_stack([r * np.cos(th), r * np.sin(th), np.full(n_floor, -h)])
    th2 = rng.random(n_wall) * 2 * np.pi
    z2 = -h * rng.random(n_wall)
    wall = np.column_stack([radius * np.cos(th2), radius * np.sin(th2), z2])
    ext = max(0.35, 4 * radius)
    xy = rng.uniform(-ext, ext, (n_road, 2))
    xy = xy[np.hypot(xy[:, 0], xy[:, 1]) > radius]
    road = np.column_stack([xy, np.zeros(len(xy))])
    pts = np.vstack([road, floor, wall])
    return P.add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=(0, 0, z0), z0=z0)


def cap_pts(radius, h, noise, seed):
    rng = np.random.default_rng(seed)
    _, RR = P.spheroidal_cap(radius, h)
    n = 12000
    r = radius * np.sqrt(rng.random(n))
    th = rng.random(n) * 2 * np.pi
    x, y = r * np.cos(th), r * np.sin(th)
    z = -(np.sqrt(RR * RR - r * r) - (RR - h))
    bowl = np.column_stack([x, y, z])
    ext = max(0.35, 4 * radius)
    xy = rng.uniform(-ext, ext, (50000, 2))
    xy = xy[np.hypot(xy[:, 0], xy[:, 1]) > radius]
    road = np.column_stack([xy, np.zeros(len(xy))])
    pts = np.vstack([road, bowl])
    return P.add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=(0, 0, z0), z0=z0)


def measure(pts, t_hole):
    q = P.preprocess(pts, VOXEL, 20, 2.0)
    plane, _, _ = P.fit_reference_plane(q, TAU, t_hole, 3.0, view_origin=(0, 0, 1.5))
    field, occ, _, _, _ = P.raster_depth(q, plane, CELL)
    roi = P.hole_roi(field, t_hole)
    if roi.sum() < 5:
        return None
    vol = float(np.where(roi, np.clip(field, 0, None), 0).sum() * CELL ** 2)
    return vol, int(roi.sum())


def main():
    out = []
    print(f"{'bentuk':>9}{'h':>5}{'t_hole':>7}{'sig':>5}{'err':>9}{'sd':>7}{'ROI':>7}")
    cases = [("silinder", 10, 5), ("silinder", 20, 5), ("silinder", 40, 5),
             ("silinder", 10, 8), ("bola", 10, 5)]
    for shape, h_mm, t_mm in cases:
        h = h_mm / 1e3
        v_true = (np.pi * R * R * h) if shape == "silinder" else P.spheroidal_cap(R, h)[0]
        for noise_mm in (0, 2):
            errs, rois = [], []
            for seed in range(5):
                gen = cylinder_pts if shape == "silinder" else cap_pts
                r = measure(gen(R, h, noise_mm / 1e3, seed), t_mm / 1e3)
                if r:
                    errs.append((r[0] - v_true) / v_true)
                    rois.append(r[1])
            e = np.array(errs)
            rec = dict(shape=shape, h_mm=h_mm, t_hole_mm=t_mm, noise_mm=noise_mm,
                       v_true_cm3=v_true * 1e6, n=len(errs),
                       err_mean=float(e.mean()) if len(e) else None,
                       err_sd=float(e.std(ddof=1)) if len(e) > 1 else None,
                       err_each=[float(x) for x in errs],
                       roi_median=float(np.median(rois)) if rois else None,
                       roi_expected=float((np.pi * R * R) / CELL ** 2))
            out.append(rec)
            print(f"{shape:>9}{h_mm:>5}{t_mm:>7}{noise_mm:>5}"
                  f"{rec['err_mean']*100:>8.1f}%{(rec['err_sd'] or 0)*100:>7.1f}"
                  f"{rec['roi_median'] or 0:>7.0f}")
    os.makedirs("data", exist_ok=True)
    json.dump(out, open("data/shape_test.json", "w", encoding="utf-8"), indent=1)
    print(f"\nROI harapan (pi r^2 / cell^2) = {np.pi*R*R/CELL**2:.0f} sel")
    print("-> data/shape_test.json")


if __name__ == "__main__":
    main()
