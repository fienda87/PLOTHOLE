"""Diagnosis kegagalan lubang dangkal + kontrol sigma=0 + pindaian t_hole dan tau.

Menjawab tiga hal:
  1. sigma = 0: apakah error tetap ada tanpa noise? (kontrol)
  2. Atribusi: pemotongan ambang ROI vs bidang referensi terkontaminasi
     (contamin, plane_rms, offset bidang, sudut bidang).
  3. Batas stabil t_hole dan tau: pindaian rapat, statistik median/IQR/laju gagal.

Baseline tunggal: voxel 2 mm, cell 2 mm, tau 5 mm, t_hole 5 mm, R2, 30 seed.
Output: data/diag_shallow.json + data/run_meta.json
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import time

import numpy as np
import scipy

import pothole as P

A = 0.075
CELL = 0.002
VOXEL = 0.002
TAU = 0.005
T_HOLE = 0.005
N_SEED = 30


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


def one(seed, h, noise, t_hole=T_HOLE, tau=TAU, voxel=VOXEL):
    pts = cap_pts(A, h, noise, seed)
    q = P.preprocess(pts, voxel, 20, 2.0)
    plane, sel, diag = P.fit_reference_plane(q, tau, t_hole, 3.0)
    if plane is None:
        return None
    field, occ, centers, _, _ = P.raster_depth(q, plane, CELL)
    roi = P.hole_roi(field, t_hole)
    uv = centers[:, :, :2]
    td = analytic(A, h, uv[:, :, 0], uv[:, :, 1]).reshape(field.shape)
    roi_true = td > 1e-9
    v_true = float(P.spheroidal_cap(A, h)[0])

    pos = np.clip(field, 0, None)
    v_est = float(np.where(roi, pos, 0).sum() * CELL ** 2)
    v_all = float(np.where(roi_true, pos, 0).sum() * CELL ** 2)  # tanpa ambang ROI
    v_signed = float(np.where(roi_true, field, 0).sum() * CELL ** 2)

    # geometri bidang vs bidang sebenarnya (z = 0, n = +z)
    road = np.abs(pts[:, 2]) < 1e-12
    d_road = P._plane_dist(pts[road], plane) if road.any() else np.array([np.nan])
    offset = float(np.mean(d_road))
    ang = float(np.degrees(np.arccos(min(1.0, abs(float(plane[0][2]))))))

    return dict(err=(v_est - v_true) / v_true,
                err_all=(v_all - v_true) / v_true,
                err_signed=(v_signed - v_true) / v_true,
                roi_est=int(roi.sum()), roi_true=int(roi_true.sum()),
                cov=float(occ[roi].mean()) if roi.sum() else float("nan"),
                plane_rms=float(diag.get("rms", np.nan)),
                contamin=float(diag.get("contamin", np.nan)),
                offset_mm=offset * 1e3, angle_deg=ang,
                d0_mm=float(plane[1]) * 1e3)


def stats(vals, fails):
    v = np.asarray(vals, float)
    q1, q3 = np.percentile(v, [25, 75])
    return dict(n=len(v), median=float(np.median(v)),
                q1=float(q1), q3=float(q3),
                mean=float(v.mean()), sd=float(v.std(ddof=1)) if len(v) > 1 else None,
                fail_rate=float(np.mean(fails)),
                min=float(v.min()), max=float(v.max()))


def main():
    t0 = time.time()
    out = {"cells": [], "t_hole_scan": [], "tau_scan": []}
    print("== 1. sigma x kedalaman, 30 seed, baseline t_hole 5 tau 5 voxel 2 ==")
    print(f"{'h':>5}{'hbar':>7}{'sig':>5}{'median':>9}{'IQR':>16}{'gagal>30%':>11}"
          f"{'rms':>7}{'contam':>8}{'off mm':>8}{'sudut':>7}{'errAll':>8}")
    for h_mm in (40, 20, 10):
        h = h_mm / 1e3
        v_true = P.spheroidal_cap(A, h)[0]
        hbar = v_true / (np.pi * A * A) * 1e3
        for noise_mm in (0, 2, 5):
            rows = [r for r in (one(s, h, noise_mm / 1e3) for s in range(N_SEED)) if r]
            errs = [r["err"] for r in rows]
            fails = [abs(e) > 0.30 for e in errs]
            st = stats(errs, fails)
            rec = dict(kind="cell", h_mm=h_mm, hbar_mm=hbar, noise_mm=noise_mm,
                       **st,
                       err_all_median=float(np.median([r["err_all"] for r in rows])),
                       err_signed_median=float(np.median([r["err_signed"] for r in rows])),
                       roi_est_median=float(np.median([r["roi_est"] for r in rows])),
                       roi_true_median=float(np.median([r["roi_true"] for r in rows])),
                       cov_median=float(np.median([r["cov"] for r in rows])),
                       plane_rms_median=float(np.median([r["plane_rms"] for r in rows])),
                       contamin_median=float(np.median([r["contamin"] for r in rows])),
                       offset_mm_median=float(np.median([r["offset_mm"] for r in rows])),
                       angle_deg_median=float(np.median([r["angle_deg"] for r in rows])),
                       d0_mm_median=float(np.median([r["d0_mm"] for r in rows])),
                       errs=errs)
            out["cells"].append(rec)
            print(f"{h_mm:>5}{hbar:>7.1f}{noise_mm:>5}{st['median']*100:>8.1f}%"
                  f"{st['q1']*100:>8.1f}…{st['q3']*100:<7.1f}"
                  f"{st['fail_rate']*100:>10.0f}%"
                  f"{rec['plane_rms_median']*1e3:>7.2f}{rec['contamin_median']:>8.2f}"
                  f"{rec['offset_mm_median']:>8.2f}{rec['angle_deg_median']:>7.2f}"
                  f"{rec['err_all_median']*100:>7.1f}%")

    print("\n== 2. pindaian t_hole (h=40, sigma=5, 10 seed) ==")
    print(f"{'t_hole':>7}{'median':>9}{'IQR':>16}{'gagal':>8}{'ROI':>8}")
    for t_mm in (2, 3, 5, 8, 10, 15):
        rows = [r for r in (one(s, 0.040, 0.005, t_hole=t_mm / 1e3) for s in range(10)) if r]
        errs = [r["err"] for r in rows]
        st = stats(errs, [abs(e) > 0.30 for e in errs])
        out["t_hole_scan"].append(dict(h_mm=40, noise_mm=5, t_hole_mm=t_mm, **st,
                                       roi_est_median=float(np.median([r["roi_est"] for r in rows])),
                                       errs=errs))
        print(f"{t_mm:>7}{st['median']*100:>8.1f}%{st['q1']*100:>8.1f}…{st['q3']*100:<7.1f}"
              f"{st['fail_rate']*100:>7.0f}%{np.median([r['roi_est'] for r in rows]):>8.0f}")

    print("\n== 3. pindaian tau (h=10, sigma=0, 10 seed) ==")
    print(f"{'tau':>6}{'median':>9}{'IQR':>16}{'gagal':>8}{'rms':>7}{'contam':>8}{'off mm':>8}")
    for tau_mm in (3, 5, 8, 12):
        rows = [r for r in (one(s, 0.010, 0.0, tau=tau_mm / 1e3) for s in range(10)) if r]
        errs = [r["err"] for r in rows]
        st = stats(errs, [abs(e) > 0.30 for e in errs])
        out["tau_scan"].append(dict(h_mm=10, noise_mm=0, tau_mm=tau_mm, **st,
                                    plane_rms_median=float(np.median([r["plane_rms"] for r in rows])),
                                    contamin_median=float(np.median([r["contamin"] for r in rows])),
                                    offset_mm_median=float(np.median([r["offset_mm"] for r in rows])),
                                    errs=errs))
        print(f"{tau_mm:>6}{st['median']*100:>8.1f}%{st['q1']*100:>8.1f}…{st['q3']*100:<7.1f}"
              f"{st['fail_rate']*100:>7.0f}%"
              f"{np.median([r['plane_rms'] for r in rows])*1e3:>7.2f}"
              f"{np.median([r['contamin'] for r in rows]):>8.2f}"
              f"{np.median([r['offset_mm'] for r in rows]):>8.2f}")

    sha = hashlib.sha256(open("pothole.py", "rb").read()).hexdigest()[:16]
    meta = dict(timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
                pothole_sha256=sha, python=platform.python_version(),
                numpy=np.__version__, scipy=scipy.__version__,
                baseline=dict(voxel_mm=VOXEL * 1e3, cell_mm=CELL * 1e3,
                              tau_mm=TAU * 1e3, t_hole_mm=T_HOLE * 1e3,
                              fill="R2", ring_factor=3.0, sor="k=20,std=2.0",
                              ransac_iters=2000, ransac_seed=0),
                geometry=dict(a_mm=A * 1e3, shape="spheroidal_cap",
                              depths_mm=[40, 20, 10], n_seed=N_SEED),
                runtime_s=round(time.time() - t0, 1))
    os.makedirs("data", exist_ok=True)
    json.dump(out, open("data/diag_shallow.json", "w", encoding="utf-8"), indent=1)
    json.dump(meta, open("data/run_meta.json", "w", encoding="utf-8"), indent=1)
    print(f"\nselesai {meta['runtime_s']} s | pothole.py sha256={sha}")
    print("-> data/diag_shallow.json, data/run_meta.json")


if __name__ == "__main__":
    main()
