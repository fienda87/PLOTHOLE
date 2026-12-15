"""Ablasi bias noise: pisahkan (a) bias kedalaman, (b) rektifikasi max(0,·), (c) pertumbuhan ROI.

Semua pada raster yang sama, 5 seed per tingkat noise.
Varian:
  A  volume bertanda pada ROI analitik (tanpa clip, ROI tetap)   -> bias murni noise
  B  clip pada ROI analitik                                       -> + efek rektifikasi
  C  clip pada ROI terestimasi (pipeline sebenarnya)              -> + efek ROI membesar
  D  bertanda pada ROI terestimasi                                -> cek arah ROI saja
Output: data/noise_ablation.json
"""
from __future__ import annotations

import json
import os

import numpy as np

import pothole as P

A, H = 0.05, 0.04
T_HOLE = 0.005


def geom(seed, noise, noise_mode="z2", z0=0.7):
    rng = np.random.default_rng(seed)
    _, R = P.spheroidal_cap(A, H)
    r = A * np.sqrt(rng.random(12000))
    th = rng.random(12000) * 2 * np.pi
    x, y = r * np.cos(th), r * np.sin(th)
    z = -(np.sqrt(R * R - r * r) - (R - H))
    bowl = np.column_stack([x, y, z])
    ext = 0.35
    xy = rng.uniform(-ext, ext, (60000, 2))
    xy = xy[np.hypot(xy[:, 0], xy[:, 1]) > A]
    road = np.column_stack([xy, np.zeros(len(xy))])
    pts = np.vstack([road, bowl])
    return P.add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=(0, 0, z0), z0=z0)


def true_depth(x, y):
    r = np.hypot(x, y)
    _, R = P.spheroidal_cap(A, H)
    z = np.zeros_like(r)
    m = r <= A
    z[m] = np.sqrt(R * R - r[m] ** 2) - (R - H)
    return np.clip(z, 0.0, None)


def one(seed, noise):
    pts = geom(seed, noise)
    q = P.preprocess(pts, 0.005, 20, 2.0)
    plane, _, _ = P.fit_reference_plane(q, 0.005, T_HOLE, 3.0)
    field, occ, centers, _, _ = P.raster_depth(q, plane, 0.002)
    c = 0.002
    uv = centers[:, :, :2]
    td = true_depth(uv[:, :, 0], uv[:, :, 1]).reshape(field.shape)
    roi_true = td > T_HOLE
    roi_est = P.hole_roi(field, T_HOLE)

    v_true = float(np.where(roi_true, td, 0).sum() * c ** 2)
    vA = float(np.where(roi_true, field, 0).sum() * c ** 2)
    vB = float(np.where(roi_true, np.clip(field, 0, None), 0).sum() * c ** 2)
    vC = float(np.where(roi_est, np.clip(field, 0, None), 0).sum() * c ** 2)
    vD = float(np.where(roi_est, field, 0).sum() * c ** 2)
    return dict(v_true=v_true,
                eA=(vA - v_true) / v_true, eB=(vB - v_true) / v_true,
                eC=(vC - v_true) / v_true, eD=(vD - v_true) / v_true,
                roi_true=int(roi_true.sum()), roi_est=int(roi_est.sum()),
                cov=float(occ[roi_est].mean()))


def main():
    out = []
    print(f"{'noise':>6}{'n':>4}{'A(tanda)':>14}{'B(+clip)':>14}{'C(+ROI)':>14}"
          f"{'D(tanda+ROI)':>15}{'ROI_true':>9}{'ROI_est':>9}")
    for noise_mm in (1, 2, 5, 10, 20):
        rows = [one(seed, noise_mm / 1e3) for seed in range(5)]
        agg = {}
        for k in ("eA", "eB", "eC", "eD"):
            v = np.array([r[k] for r in rows])
            agg[k] = (float(v.mean()), float(v.std(ddof=1)))
        # selisih berpasangan per seed (bukan selisih rata-rata)
        pair_ba = np.array([r["eB"] - r["eA"] for r in rows])
        pair_cb = np.array([r["eC"] - r["eB"] for r in rows])
        rec = dict(noise_mm=noise_mm,
                   eA=agg["eA"], eB=agg["eB"], eC=agg["eC"], eD=agg["eD"],
                   pair_BA=[float(pair_ba.mean()), float(pair_ba.std(ddof=1))],
                   pair_CB=[float(pair_cb.mean()), float(pair_cb.std(ddof=1))],
                   per_seed=[{k: float(r[k]) for k in ("eA", "eB", "eC", "eD")} for r in rows],
                   roi_true=float(np.mean([r["roi_true"] for r in rows])),
                   roi_est=float(np.mean([r["roi_est"] for r in rows])),
                   cov=float(np.mean([r["cov"] for r in rows])))
        out.append(rec)
        print(f"{noise_mm:>6}{len(rows):>4}"
              f"{agg['eA'][0]*100:>8.1f}±{agg['eA'][1]*100:<4.1f}"
              f"{agg['eB'][0]*100:>8.1f}±{agg['eB'][1]*100:<4.1f}"
              f"{agg['eC'][0]*100:>8.1f}±{agg['eC'][1]*100:<4.1f}"
              f"{agg['eD'][0]*100:>9.1f}±{agg['eD'][1]*100:<4.1f}"
              f"{rec['roi_true']:>9.0f}{rec['roi_est']:>9.0f}")
    print("\nselisih berpasangan (mean ± sd antar seed):")
    for r in out:
        print(f"  {r['noise_mm']:>2} mm  B-A = {r['pair_BA'][0]*100:+6.2f} ± {r['pair_BA'][1]*100:4.2f} pp"
              f"   C-B = {r['pair_CB'][0]*100:+7.2f} ± {r['pair_CB'][1]*100:5.2f} pp")
    os.makedirs("data", exist_ok=True)
    with open("data/noise_ablation.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("\nA = bias noise murni | B-A = rektifikasi | C-B = ROI membesar | C = pipeline")
    print("-> data/noise_ablation.json")


if __name__ == "__main__":
    main()
