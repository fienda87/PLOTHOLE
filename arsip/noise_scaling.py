"""Dua uji lanjutan:

1. Skala bias terhadap kedalaman rata-rata h = V/A.
   Klaim yang diuji: error relatif naik saat lubang lebih dangkal (sigma/h membesar).
2. Aturan orientasi berbasis pose kamera (origin) vs aturan ekor 3*tau.
   Klaim yang diuji: origin memberi hasil identik pada data normal, tanpa bergantung tau.
Output: data/noise_scaling.json
"""
from __future__ import annotations

import json
import os

import numpy as np

import pothole as P

T_HOLE = 0.005
CELL = 0.002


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


def analytic(a, h, x, y):
    r = np.hypot(x, y)
    _, R = P.spheroidal_cap(a, h)
    z = np.zeros_like(r)
    m = r <= a
    z[m] = np.sqrt(R * R - r[m] ** 2) - (R - h)
    return np.clip(z, 0.0, None)


def pipeline(pts, h, orient_origin=None):
    q = P.preprocess(pts, 0.005, 20, 2.0)
    plane, _, _ = P.fit_reference_plane(q, 0.005, T_HOLE, 3.0)
    n, d0 = plane
    if orient_origin is not None:
        # origin kamera harus berada di sisi positif bidang
        if np.dot(n, np.asarray(orient_origin, float)) + d0 < 0:
            n, d0 = -n, -d0
        plane = (n, d0)
    field, occ, centers, _, _ = P.raster_depth(q, plane, CELL)
    roi = P.hole_roi(field, T_HOLE)
    vol = float(np.where(roi, np.clip(field, 0, None), 0).sum() * CELL ** 2)
    return vol, float(occ[roi].mean()), plane


def main():
    out = {"scaling": [], "orientation": []}

    print("== 1. Skala error terhadap h = V/A (cell 2 mm, 3 seed) ==")
    cases = [(0.05, 0.04), (0.15, 0.015), (0.10, 0.010)]
    print(f"{'a x h (mm)':>14}{'h=V/A':>8}{'noise':>7}{'err rata2':>12}{'sd':>7}")
    for a, h in cases:
        v_true = P.spheroidal_cap(a, h)[0]
        hbar = v_true / (np.pi * a * a) * 1e3
        for noise_mm in (2, 5):
            errs = []
            for seed in range(3):
                pts = cap_pts(a, h, noise_mm / 1e3, seed)
                q = P.preprocess(pts, 0.005, 20, 2.0)
                plane, _, _ = P.fit_reference_plane(q, 0.005, T_HOLE, 3.0)
                field, occ, centers, _, _ = P.raster_depth(q, plane, CELL)
                uv = centers[:, :, :2]
                td = analytic(a, h, uv[:, :, 0], uv[:, :, 1]).reshape(field.shape)
                roi = P.hole_roi(field, T_HOLE)
                vol = float(np.where(roi, np.clip(field, 0, None), 0).sum() * CELL ** 2)
                errs.append((vol - v_true) / v_true)
            e = np.array(errs)
            out["scaling"].append(dict(a_mm=a * 1e3, h_mm=h * 1e3, hbar_mm=hbar,
                                       noise_mm=noise_mm,
                                       err_mean=float(e.mean()), err_sd=float(e.std())))
            print(f"{a*1e3:>6.0f} x {h*1e3:<5.0f}{hbar:>8.1f}{noise_mm:>7}"
                  f"{e.mean()*100:>11.1f}%{e.std()*100:>6.1f}")

    print("\n== 2. Orientasi: ekor 3*tau vs pose kamera (origin) ==")
    for (a, h) in cases:
        v_true = P.spheroidal_cap(a, h)[0]
        for noise_mm in (1, 5):
            for seed in range(2):
                pts = cap_pts(a, h, noise_mm / 1e3, seed)
                v_tail, _, _ = pipeline(pts, h)
                v_org, _, _ = pipeline(pts, h, orient_origin=(0, 0, 0))
                out["orientation"].append(dict(
                    a_mm=a * 1e3, h_mm=h * 1e3, noise_mm=noise_mm, seed=seed,
                    v_tail=v_tail, v_origin=v_org, v_true=v_true,
                    ok_tail=bool(v_tail > 0.3 * v_true), ok_origin=bool(v_org > 0.3 * v_true)))
    ok_t = sum(r["ok_tail"] for r in out["orientation"])
    ok_o = sum(r["ok_origin"] for r in out["orientation"])
    diffs = [abs(r["v_origin"] - r["v_tail"]) / r["v_true"] for r in out["orientation"]
             if r["ok_tail"] and r["ok_origin"]]
    print(f"n={len(out['orientation'])}  berhasil ekor = {ok_t}  berhasil origin = {ok_o}")
    if diffs:
        print(f"|beda| saat keduanya berhasil: maks {max(diffs)*100:.3f}%  median {np.median(diffs)*100:.3f}%")
    for r in out["orientation"]:
        if not r["ok_tail"] or not r["ok_origin"]:
            print(f"  GAGAL a={r['a_mm']:.0f} h={r['h_mm']:.0f} noise={r['noise_mm']} "
                  f"seed={r['seed']} ekor={r['v_tail']*1e6:.1f} origin={r['v_origin']*1e6:.1f} cm3")

    os.makedirs("data", exist_ok=True)
    with open("data/noise_scaling.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("-> data/noise_scaling.json")


if __name__ == "__main__":
    main()
