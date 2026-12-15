"""Ulang semua tabel lubang dangkal di B1 (orientasi pose kamera), plus:
  - inflasi luas ROI terhadap luas GT (terpisah dari volume)
  - offset bidang dinormalkan delta/hbar
  - variasi seed RANSAC (bukan hanya seed titik)
  - silinder tanpa titik dinding (uji artefak bias positif)
Output: data/b1_rerun.json
"""
from __future__ import annotations

import json
import os
import time

import numpy as np

import pothole as P

A = 0.075
CELL = 0.002
VOXEL = 0.002
TAU = 0.005
T_HOLE = 0.005
CAM = (0.0, 0.0, 1.5)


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


def cyl_pts(radius, h, noise, seed, wall=True, noise_mode="z2", z0=0.7):
    rng = np.random.default_rng(seed)
    n_floor, n_road = 12000, 50000
    r = radius * np.sqrt(rng.random(n_floor))
    th = rng.random(n_floor) * 2 * np.pi
    floor = np.column_stack([r * np.cos(th), r * np.sin(th), np.full(n_floor, -h)])
    parts = [floor]
    if wall:
        n_wall = 4000
        th2 = rng.random(n_wall) * 2 * np.pi
        z2 = -h * rng.random(n_wall)
        parts.append(np.column_stack([radius * np.cos(th2), radius * np.sin(th2), z2]))
    ext = max(0.35, 4 * radius)
    xy = rng.uniform(-ext, ext, (n_road, 2))
    xy = xy[np.hypot(xy[:, 0], xy[:, 1]) > radius]
    parts.append(np.column_stack([xy, np.zeros(len(xy))]))
    pts = np.vstack(parts)
    return P.add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=(0, 0, z0), z0=z0)


def analytic(a, h, x, y):
    r = np.hypot(x, y)
    _, R = P.spheroidal_cap(a, h)
    z = np.zeros_like(r)
    m = r <= a
    z[m] = np.sqrt(R * R - r[m] ** 2) - (R - h)
    return np.clip(z, 0.0, None)


def one(seed, h, noise, t_hole=T_HOLE, tau=TAU):
    pts = cap_pts(A, h, noise, seed)
    q = P.preprocess(pts, VOXEL, 20, 2.0)
    plane, _, diag = P.fit_reference_plane(q, tau, t_hole, 3.0,
                                         rng=np.random.default_rng(1000 + seed),
                                         view_origin=CAM)
    if plane is None:
        return None
    field, occ, centers, _, _ = P.raster_depth(q, plane, CELL)
    roi = P.hole_roi(field, t_hole)
    uv = centers[:, :, :2]
    td = analytic(A, h, uv[:, :, 0], uv[:, :, 1]).reshape(field.shape)
    roi_true = td > 1e-9
    v_true = float(P.spheroidal_cap(A, h)[0])
    vol = float(np.where(roi, np.clip(field, 0, None), 0).sum() * CELL ** 2)
    hbar = v_true / (np.pi * A * A)
    road = np.abs(pts[:, 2]) < 1e-12
    off = float(np.mean(P._plane_dist(pts[road], plane))) if road.any() else np.nan
    return dict(err=(vol - v_true) / v_true,
                roi_ratio=float(roi.sum() / max(roi_true.sum(), 1)),
                plane_rms=float(diag.get("rms", np.nan)),
                offset_mm=off * 1e3, delta_over_hbar=off / hbar,
                vol_positive=bool(vol > 0))


def summ(vals, fails, extra=None):
    v = np.asarray(vals, float)
    q1, q3 = np.percentile(v, [25, 75])
    rng = np.random.default_rng(0)
    med = np.array([np.median(rng.choice(v, len(v), replace=True)) for _ in range(2000)])
    rec = dict(n=len(v), median=float(np.median(v)), q1=float(q1), q3=float(q3),
               ci_lo=float(np.percentile(med, 2.5)), ci_hi=float(np.percentile(med, 97.5)),
               fail_rate=float(np.mean(fails)), min=float(v.min()), max=float(v.max()),
               errs=[float(x) for x in v])
    if extra:
        rec.update(extra)
    return rec


def main():
    t0 = time.time()
    out = {"cells": [], "t_hole_scan": [], "tau_scan": [], "cyl_nowall": []}

    print("== B1: sigma x kedalaman, 30 seed, orientasi pose kamera ==")
    print(f"{'h':>5}{'sig':>5}{'median':>9}{'CI95':>18}{'gagal':>7}"
          f"{'ROI/GT':>8}{'d/hbar':>8}{'vol>0':>7}")
    for h_mm in (40, 20, 10):
        h = h_mm / 1e3
        for noise_mm in (0, 2, 5):
            rows = [r for r in (one(s, h, noise_mm / 1e3) for s in range(30)) if r]
            st = summ([r["err"] for r in rows], [abs(r["err"]) > 0.30 for r in rows],
                      extra=dict(h_mm=h_mm, noise_mm=noise_mm,
                                 roi_ratio_median=float(np.median([r["roi_ratio"] for r in rows])),
                                 plane_rms_median=float(np.median([r["plane_rms"] for r in rows])),
                                 offset_mm_median=float(np.median([r["offset_mm"] for r in rows])),
                                 delta_over_hbar_median=float(np.median([r["delta_over_hbar"] for r in rows])),
                                 all_positive=bool(all(r["vol_positive"] for r in rows))))
            out["cells"].append(st)
            print(f"{h_mm:>5}{noise_mm:>5}{st['median']*100:>8.1f}%"
                  f"{st['ci_lo']*100:>8.1f}…{st['ci_hi']*100:<8.1f}"
                  f"{st['fail_rate']*100:>6.0f}%{st['roi_ratio_median']:>8.3f}"
                  f"{st['delta_over_hbar_median']*100:>7.2f}%{str(st['all_positive']):>7}")

    print("\n== pindaian t_hole (h=40, sigma=5, 10 seed, B1) ==")
    print(f"{'t':>4}{'median':>9}{'CI95':>17}{'ROI/GT':>8}")
    for t_mm in (2, 3, 5, 8, 10, 15):
        rows = [r for r in (one(s, 0.040, 0.005, t_hole=t_mm / 1e3) for s in range(10)) if r]
        st = summ([r["err"] for r in rows], [abs(r["err"]) > 0.30 for r in rows],
                  extra=dict(t_hole_mm=t_mm, h_mm=40, noise_mm=5,
                             roi_ratio_median=float(np.median([r["roi_ratio"] for r in rows]))))
        out["t_hole_scan"].append(st)
        print(f"{t_mm:>4}{st['median']*100:>8.1f}%{st['ci_lo']*100:>8.1f}…{st['ci_hi']*100:<8.1f}"
              f"{st['roi_ratio_median']:>8.3f}")

    print("\n== pindaian tau (h=10, sigma=0, 10 seed, B1) ==")
    print(f"{'tau':>5}{'median':>9}{'CI95':>17}{'ROI/GT':>8}{'d/hbar':>8}{'vol>0':>7}")
    for tau_mm in (3, 5, 8, 12):
        rows = [r for r in (one(s, 0.010, 0.0, tau=tau_mm / 1e3) for s in range(10)) if r]
        st = summ([r["err"] for r in rows], [abs(r["err"]) > 0.30 for r in rows],
                  extra=dict(tau_mm=tau_mm, h_mm=10, noise_mm=0,
                             roi_ratio_median=float(np.median([r["roi_ratio"] for r in rows])),
                             delta_over_hbar_median=float(np.median([r["delta_over_hbar"] for r in rows])),
                             all_positive=bool(all(r["vol_positive"] for r in rows))))
        out["tau_scan"].append(st)
        print(f"{tau_mm:>5}{st['median']*100:>8.1f}%{st['ci_lo']*100:>8.1f}…{st['ci_hi']*100:<8.1f}"
              f"{st['roi_ratio_median']:>8.3f}{st['delta_over_hbar_median']*100:>7.2f}%"
              f"{str(st['all_positive']):>7}")

    print("\n== silinder tanpa titik dinding (h=40, sigma=0, 5 seed) ==")
    v_true = np.pi * 0.050 ** 2 * 0.040
    for wall in (True, False):
        errs = []
        for s in range(5):
            pts = cyl_pts(0.050, 0.040, 0.0, s, wall=wall)
            q = P.preprocess(pts, VOXEL, 20, 2.0)
            plane, _, _ = P.fit_reference_plane(q, TAU, T_HOLE, 3.0,
                                               rng=np.random.default_rng(1000 + s),
                                               view_origin=CAM)
            field, occ, _, _, _ = P.raster_depth(q, plane, CELL)
            roi = P.hole_roi(field, T_HOLE)
            vol = float(np.where(roi, np.clip(field, 0, None), 0).sum() * CELL ** 2)
            errs.append((vol - v_true) / v_true)
        rec = dict(wall=wall, median=float(np.median(errs)),
                   each=[float(x) for x in errs])
        out["cyl_nowall"].append(rec)
        print(f"  dinding={'ada' if wall else 'tidak':<6} median {rec['median']*100:+.2f}%")

    os.makedirs("data", exist_ok=True)
    json.dump(out, open("data/b1_rerun.json", "w", encoding="utf-8"), indent=1)
    print(f"\nselesai {time.time()-t0:.0f} s -> data/b1_rerun.json")


if __name__ == "__main__":
    main()
