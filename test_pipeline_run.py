# -*- coding: utf-8 -*-
"""Cek pipeline penuh pada sesi aspal datar yang ada (tanpa kamera).

Jalankan: python test_pipeline_run.py [folder ...]
Tanpa argumen: semua data/datar_* berstatus pilot-e2/valid.
Assert: bidang RANSAC terbentuk dan RMS wajar; tidak ada klaim performa lubang.
"""
import glob
import io
import os
import sys
import time

import numpy as np

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

import features as F  # noqa: E402
import pothole as P  # noqa: E402

RM, T_HOLE, CELL = 0.005, 0.005, 0.002


def run(folder):
    t0 = time.time()
    med = np.load(os.path.join(folder, "depth_median.npy"))
    K = np.load(os.path.join(folder, "K.npy"))
    fx, fy, cx, cy = (float(K[0][0]), float(K[1][1]), float(K[0][2]), float(K[1][2]))
    valid_pct = np.isfinite(med).mean() * 100 if np.isnan(med).any() else (med > 0).mean() * 100
    med = P.crop_working_range(med)  # buang tepi frame + di luar +-10% jarak median
    pts = P.pointcloud_from_depth(med, fx, fy, cx, cy, max_range=2.0, min_range=0.2)
    assert len(pts) > 10_000, f"{folder}: cloud terlalu kecil ({len(pts)})"
    pts_p = P.preprocess(pts, voxel=0.005, sor_k=20, sor_std=2.0)
    assert len(pts_p) > 1_000, f"{folder}: preprocess menyisakan {len(pts_p)} titik"

    plane, inl, diag = P.fit_reference_plane(pts_p, thresh=RM, t_hole=T_HOLE,
                                             ring_factor=3.0, rng=np.random.default_rng(0),
                                             view_origin=(0.0, 0.0, 0.0))
    assert plane is not None, f"{folder}: RANSAC plane gagal"
    n, d = plane
    rms = float(diag.get("rms", np.nan))
    assert np.isfinite(rms) and rms < 0.02, f"{folder}: plane RMS {rms}"

    field, occ, centers, _, _ = P.raster_depth(pts_p, plane, cell=CELL)
    roi = P.hole_roi(field, t_hole=T_HOLE)  # raster_depth sudah isi sel kosong (nearest)
    n_roi = int(roi.sum())
    vol_cm3 = float(np.where(roi, np.clip(field, 0, None), 0.0).sum() * CELL ** 2 * 1e6) if n_roi else 0.0
    d_all = P._plane_dist(pts_p, plane)
    spread_mm = float(np.percentile(d_all, 95) - np.percentile(d_all, 5)) * 1e3
    tilt_deg = float(np.degrees(np.arccos(min(abs(n[2]), 1.0))))  # 0 = kamera nadir
    res = P.measure(pts, view_origin=(0.0, 0.0, 0.0))
    assert res.length > 0 and np.isfinite(res.volume), f"{folder}: measure tidak valid"
    canon = f"L={res.length*1e3:.0f} W={res.width*1e3:.0f} depth={res.max_depth*1e3:.0f}mm vol={res.volume*1e6:.0f}cm3"

    feats, finfo = F.compute_features(med, K)
    assert finfo["plane_rms"] is not None, f"{folder}: fitur tanpa plane"
    fsum = {k: float(np.nanmedian(feats[k])) for k in ("h", "theta", "kappa", "roughness")}
    dt = time.time() - t0
    return dict(folder=os.path.basename(folder), valid_pct=valid_pct, n_pts=len(pts),
                n_pts_p=len(pts_p), rms=rms, inlier=float(diag.get("inlier_ratio", np.nan)),
                n_roi=n_roi, vol_cm3=vol_cm3, n=float(np.linalg.norm(n)),
                fsum=fsum, dt=dt, spread=spread_mm, canon=canon, tilt=tilt_deg)


def main(argv):
    folders = argv or sorted(glob.glob(os.path.join(ROOT, "data", "datar_*")))
    assert folders, "tidak ada folder data/datar_*"
    print(f"{'folder':26s} {'valid%':>6s} {'pts':>7s} {'prep':>7s} {'rms_mm':>6s} {'p5-95_mm':>8s} {'inl%':>5s} {'roi':>6s} {'vol_cm3':>8s} {'t_s':>5s}")
    for f in folders:
        r = run(f)
        print(f"{r['folder']:26s} {r['valid_pct']:6.1f} {r['n_pts']:7d} {r['n_pts_p']:7d} "
              f"{r['rms']*1e3:6.2f} {r['spread']:8.1f} {r['inlier']*100:5.1f} {r['n_roi']:6d} {r['vol_cm3']:8.1f} {r['dt']:5.1f}")
        print("   fitur p50: h=%.2fmm theta=%.2fdeg kappa=%.4f rough=%.2fmm"
              % (r["fsum"]["h"] * 1e3, r["fsum"]["theta"], r["fsum"]["kappa"], r["fsum"]["roughness"] * 1e3))
        print("   measure():", r["canon"])
        print("   kemiringan kamera: %.1f deg (target <5)" % r["tilt"])
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
