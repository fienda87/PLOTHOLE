"""Fitur geometri lokal per piksel untuk segmentasi biner pothole (v5.2).

Fitur (konteks v5.2):
  h_i  relative depth : jarak titik ke bidang referensi (RANSAC 2 pass, pothole.py)
  theta_i sudut normal: sudut normal lokal (gradien grid) vs normal bidang
  kappa_i curvature   : lambda0/(lambda0+lambda1+lambda2) dari PCA lokal
  R_i    roughness    : sqrt(lambda0) = RMS residu lokal terhadap bidang lokal

Semua fitur dihitung di grid piksel (cloud terstruktur dari depth_median + K).
Kovarians lokal diakumulasi dengan uniform_filter (cepat, deterministik);
eigen 3x3 simetris pakai np.linalg.eigh batched (benar tanpa rumus tertutup).

Pilot kestabilan (selftest): di bidang datar sintetis + derau sigma 2,71 mm
(0,7 m), fitur harus dekat nol; di lubang sintetis (a=100 mm, h=40 mm) fitur
harus terpisah jelas. Laporan = tabel sinyal vs derau.

Pemakaian:
    python features.py --selftest
    python features.py --session data/lubang01_0p70m_123456 [--out npz]
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
from scipy import ndimage

import pothole as P

VALIDITY_CONFIG = os.environ.get("POTHOLE_VALIDITY_CONFIG") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "config", "validity-2026-12-24-pilot.json")
CFG_KEYS = ("margin_l", "margin_r", "margin_t", "margin_b",
            "band_near", "band_far", "zmed_box")


def _load_validity_config(path=VALIDITY_CONFIG):
    """Baca parameter margin/pita dari JSON. Hilang/tidak ada -> kosong."""
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
        return {k: c[k] for k in CFG_KEYS if k in c}
    return {}


DEFAULTS = dict(win=31,       # jendela tetangga (px); 31 px ~ 22 mm @0,7 m.
                              # <15 px: galat normal ~15 deg (deraa >> span XY)
                min_pts=200,  # minimal tetangga valid dalam jendela (~20% win^2)
                ransac_thresh=0.005,
                t_hole=0.005,
                ring_max_factor=3.0,
                voxel=0.005,  # pra-proses hanya untuk cabang bidang referensi
                sor_k=20,
                sor_std=2.0,
                **_load_validity_config())  # margin/pita dari config/validity-*.json


# ---------------------------------------------------------------- PCA lokal
def local_pca(grid, valid, win=7, min_pts=16):
    """Fitur lokal per piksel dari jendela win x win.

    Metode (PCA lokal standar, Weinmann/Rusu): dalam jendela, fit bidang lokal
    (eigenvector lambda terkecil), lalu:
      roughness = RMS residu terhadap bidang lokal
      curvature = lambda_lo/(lambda_lo+lambda_mid+lambda_hi)  (surface variation, dijepit 0-1)
      normal    = normal bidang lokal (menghadap kamera)
    Eigen 3x3 via eigh batched; residu RMS dihitung analitik dari momen:
    var_res = vzz + a^2 vxx + b^2 vyy + 2ab vxy - 2a vxz - 2b vyz
    dengan (a,b) = kemiringan bidang lokal dari normal.

    grid: (H,W,3) koordinat titik; valid: (H,W) bool.
    Return dict: resid_rms, curvature, normal (H,W,3), n_local, ok.
    """
    v = valid.astype(np.float64)
    X = np.where(valid, grid[..., 0], 0.0)
    Y = np.where(valid, grid[..., 1], 0.0)
    Z = np.where(valid, grid[..., 2], 0.0)
    vals = {"x": X, "y": Y, "z": Z}
    s = win * win

    def wsum(f):
        return ndimage.uniform_filter(f, size=win, mode="constant") * s

    sums = {k: wsum(f) for k, f in vals.items()}
    n = wsum(v)
    ok = n >= min_pts
    denom = np.where(ok, n, 1.0)
    mean = {k: sums[k] / denom for k in vals}
    cov = np.empty(valid.shape + (3, 3))
    idx = {("x", "x"): (0, 0), ("x", "y"): (0, 1), ("x", "z"): (0, 2),
           ("y", "y"): (1, 1), ("y", "z"): (1, 2), ("z", "z"): (2, 2)}
    for (a, b), (i, j) in idx.items():
        c = wsum(vals[a] * vals[b]) / denom - mean[a] * mean[b]
        cov[..., i, j] = c
        cov[..., j, i] = c

    eigval, eigvec = np.linalg.eigh(cov)  # ascending
    lo, mid, hi = eigval[..., 0], eigval[..., 1], eigval[..., 2]

    # Normal DARI REGRESI BIDANG LOKAL, bukan eigenvector lambda-kecil.
    # Alasan: pada grid sampling (jendela 7 px = ~5 mm span XY), variance XY
    # sistematis (~2.9 mm^2) bisa LEBIH KECIL dari variance derau Z (sigma^2
    # ~7.3 mm^2 @0.7m), sehingga eigenvector lambda-kecil jatuh ke arah XY,
    # bukan normal. Regresi Z ~ aX + bY + c selalu menempatkan Z sebagai
    # variabel dependen -> normal = (-a,-b,1)/norm, konsisten dengan fisika
    # depth sensor (derau di sumbu pandang).
    vxx, vxy = cov[..., 0, 0], cov[..., 0, 1]
    vxz, vyy = cov[..., 0, 2], cov[..., 1, 1]
    vyz, vzz = cov[..., 1, 2], cov[..., 2, 2]
    det_ab = vxx * vyy - vxy * vxy
    weak = np.abs(det_ab) < 1e-18
    inv = 1.0 / np.where(weak, 1.0, det_ab)
    a = np.where(weak, 0.0, (vxz * vyy - vyz * vxy) * inv)   # slope X
    b = np.where(weak, 0.0, (vyz * vxx - vxz * vxy) * inv)   # slope Y
    # var residu regresi: vzz - [a,b] . [vxz, vyz]
    var_res = vzz - a * vxz - b * vyz
    resid_rms = np.sqrt(np.clip(var_res, 0.0, None))
    normal = np.stack([-a, -b, np.ones_like(a)], axis=-1)  # bidang z - a x - b y - c = 0
    nn = np.linalg.norm(normal, axis=-1)
    normal = normal / np.where(nn > 1e-12, nn, 1.0)[..., None]
    normal = np.where(ok[..., None] & (nn > 1e-12)[..., None], normal, np.nan)

    # curvature (surface variation Weinmann dkk.): lo/(lo+mid+hi), dijepit 0-1
    tr = lo + mid + hi
    curvature = np.clip(lo / np.maximum(tr, 1e-15), 0.0, 1.0)  # surface variation lambda0/sum(lambda)
    return dict(resid_rms=resid_rms, curvature=curvature, normal=normal,
                n_local=np.where(ok, n, 0), ok=ok, lo=lo, mid=mid, hi=hi)


# ---------------------------------------------------------------- pipeline fitur
def compute_features(depth_m, K, view_origin=(0.0, 0.0, 0.0), **kw):
    """depth_median (m, NaN/0 invalid) + K -> fitur per piksel (dict).

    Fitur dihitung pada grid kedalaman asli. Bidang referensi dicari dari
    cloud hasil SOR + voxel grid (sesuai naskah v120, Subbab 3.3.3).
    """
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    h, w = depth_m.shape
    p = {**DEFAULTS, **kw}
    valid = np.isfinite(depth_m) & (depth_m > 0.05) & (depth_m < 3.0)
    ys, xs = np.mgrid[0:h, 0:w]
    # margin tepi (kandidat sementara)
    valid &= (xs >= p["margin_l"]) & (xs <= w - 1 - p["margin_r"])
    valid &= (ys >= p["margin_t"]) & (ys <= h - 1 - p["margin_b"])
    # pita z adaptif; zmed dari piksel valid di wilayah tengah andal
    x0, x1, y0, y1 = p["zmed_box"]
    box = valid & (xs >= x0) & (xs <= x1) & (ys >= y0) & (ys <= y1)
    if box.any():
        zmed = float(np.median(depth_m[box]))
        valid &= (depth_m >= zmed - p["band_near"]) & (depth_m <= zmed + p["band_far"])
    z = np.where(valid, depth_m, 1.0)
    grid = np.stack([(xs - cx) * z / fx, (ys - cy) * z / fy, z], axis=-1)
    return _features_from_grid(grid, valid, view_origin=view_origin, **kw)


# ---------------------------------------------------------------- selftest pilot
def _render_grid(a=0.05, h_depth=0.04, z0=0.7, K=None, shape=(720, 1280),
                 noise=0.00271, seed=0, hole=True):
    """Depth map sintetis: bidang datar (+ lubang tutup bola LEBIH DALAM dari
    kamera, seperti pothole nyata) + derau z. Ini konstruksi depth, BUKAN cloud;
    derau diterapkan pada depth (z) sebagaimana sensor mengukur, sehingga
    galat juga ikut menggeser posisi x,y (efek tilt aspal)."""
    K = K if K is not None else np.array([[981.8876, 0, 630.9347],
                                          [0, 981.8876, 370.7950],
                                          [0, 0, 1]])
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    hpx, wpx = shape
    ys, xs = np.mgrid[0:hpx, 0:wpx]
    x = (xs - cx) * z0 / fx
    y = (ys - cy) * z0 / fy
    z = np.full(shape, z0)
    if hole:
        R = (a * a + h_depth * h_depth) / (2 * h_depth)
        r = np.hypot(x, y)
        cap = np.sqrt(np.maximum(R * R - r * r, 0.0)) - (R - h_depth)
        z = z0 + np.where(r < a, cap, 0.0)  # lebih jauh dari kamera = lebih dalam
        # interior kasar seperti aspal rusak: derau tambahan 3x di dalam lubang
        rng2 = np.random.default_rng(seed + 777)
        z = z + np.where(r < a, rng2.normal(0, 3 * noise, shape), 0.0)
        x = (xs - cx) * z / fx
        y = (ys - cy) * z / fy
    rng = np.random.default_rng(seed)
    z_noisy = z + rng.normal(0.0, noise, shape)
    # reconstruksi x,y dari z_noisy (ray per piksel konsisten, seperti cloud asli)
    x_noisy = (xs - cx) * z_noisy / fx
    y_noisy = (ys - cy) * z_noisy / fy
    gt = np.ones(shape, np.uint8) if hole else np.zeros(shape, np.uint8)
    if hole:
        gt[np.hypot(x, y) >= a * 0.95] = 0
    return z_noisy, x_noisy, y_noisy, gt, K


def compute_features_from_depth(z_noisy, x_noisy, y_noisy, K, **kw):
    """Fitur dari grid xyz siap pakai (untuk selftest / eksternal)."""
    h, w = z_noisy.shape
    valid = np.isfinite(z_noisy) & (z_noisy > 0.05) & (z_noisy < 3.0)
    grid = np.stack([x_noisy, y_noisy, z_noisy], axis=-1)
    return _features_from_grid(grid, valid, **kw)


def _features_from_grid(grid, valid, plane=None, view_origin=(0.0, 0.0, 0.0), **kw):
    p = {**DEFAULTS, **kw}
    diag = {}
    if plane is None:
        cloud = P.preprocess(grid[valid], p["voxel"], p["sor_k"], p["sor_std"])
        plane, _, diag = P.fit_reference_plane(
            cloud, p["ransac_thresh"], p["t_hole"], p["ring_max_factor"],
            view_origin=view_origin)
        if plane is None:
            raise RuntimeError("plane fit gagal")
    n_ref, d0 = plane
    dist = np.where(valid[..., None], grid, 0.0) @ n_ref + d0
    h_i = np.where(valid, -dist, np.nan)
    loc = local_pca(grid, valid, p["win"], p["min_pts"])
    nrm = loc["normal"]
    cosang = np.clip(np.abs(nrm @ n_ref), 0.0, 1.0)
    theta = np.degrees(np.arccos(cosang))
    feats = dict(h=h_i, theta=np.where(loc["ok"], theta, np.nan),
                 kappa=np.where(loc["ok"], loc["curvature"], np.nan),
                 roughness=np.where(loc["ok"], loc["resid_rms"], np.nan),
                 n_local=loc["n_local"], normal=nrm)
    info = dict(plane_normal=n_ref.tolist(), plane_d=float(d0),
                plane_rms=diag.get("rms") if plane else None,
                inlier_ratio=diag.get("inlier_ratio") if plane else None,
                n_valid=int(valid.sum()))
    return feats, info


def _summarize(feats, key, mask):
    v = feats[key][mask & np.isfinite(feats[key])]
    if len(v) == 0:
        return (np.nan, np.nan)
    return float(np.median(v)), float(np.percentile(v, 95))


def selftest():
    ok = True

    def check(name, cond, info=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {name} {info}")

    sigma = 0.00271  # derau E2 pada 0,7 m
    z0 = 0.7

    # --- bidang datar: semua fitur harus dekat nol
    z, x, y, _, K = _render_grid(hole=False, noise=sigma, seed=1)
    feats, info = compute_features_from_depth(z, x, y, K)
    keys = ("h", "theta", "kappa", "roughness")
    flat = {k: _summarize(feats, k, np.ones_like(z, bool)) for k in keys}
    print("BIDANG DATAR (median, p95):")
    for k, (med, p95) in flat.items():
        u = 1e3 if k in ("h", "roughness") else 1.0
        un = "mm" if u == 1e3 else ("deg" if k == "theta" else "")
        print(f"  {k:9s} {med*u:8.3f} {p95*u:8.3f} {un}")

    check("flat: |h| median < 1 mm", abs(flat["h"][0]) < 0.001,
          f"{flat['h'][0]*1000:.2f} mm")
    check("flat: h p95 < 3 sigma", flat["h"][1] < 3 * sigma,
          f"{flat['h'][1]*1000:.2f} mm < {3*sigma*1000:.2f}")
    check("flat: roughness ~ 0.5-5x sigma",
          0.5 * sigma < flat["roughness"][0] < 5 * sigma,
          f"{flat['roughness'][0]*1000:.2f} mm")
    check("flat: theta median < 5 deg (win 31 = 22 mm, SE ~0.8 deg)",
          flat["theta"][0] < 5.0, f"{flat['theta'][0]:.2f} deg")
    check("flat: kappa median < 0.2 (lambda0 = sigma^2 derau dominant)",
          flat["kappa"][0] < 0.2, f"{flat['kappa'][0]:.4f}")

    # --- lubang: fitur harus memisahkan pothole vs jalan
    z, x, y, gt, K = _render_grid(hole=True, noise=sigma, seed=2)
    feats, _ = compute_features_from_depth(z, x, y, K)
    inside = (gt == 1)
    outside = (gt == 0)
    hole = {k: _summarize(feats, k, inside) for k in keys}
    out = {k: _summarize(feats, k, outside) for k in keys}
    print("\nLUBANG (a=100 mm, h=40 mm) dalam vs luar (median):")
    for k in keys:
        u = 1e3 if k in ("h", "roughness") else 1.0
        un = "mm" if u == 1e3 else ("deg" if k == "theta" else "")
        print(f"  {k:9s} dalam {hole[k][0]*u:8.3f} {un} | luar {out[k][0]*u:8.3f} {un}")

    check("lubang: h dalam > 10 mm (median tutup bola ~14 mm)",
          hole["h"][0] > 0.010, f"{hole['h'][0]*1000:.1f} mm")
    check("lubang: h dalam >> h luar p95", hole["h"][0] > 2.5 * flat["h"][1],
          f"{hole['h'][0]*1000:.1f} vs {flat['h'][1]*1000:.1f} mm")
    check("lubang: theta dalam > flat p95", hole["theta"][0] > flat["theta"][1],
          f"{hole['theta'][0]:.1f} vs {flat['theta'][1]:.1f} deg")
    check("lubang: roughness dalam > luar",
          hole["roughness"][0] > flat["roughness"][0],
          f"{hole['roughness'][0]*1000:.2f} vs {flat['roughness'][0]*1000:.2f} mm")
    check("lubang: kappa dalam > flat median",
          hole["kappa"][0] > flat["kappa"][0],
          f"{hole['kappa'][0]:.3f} vs {flat['kappa'][0]:.3f}")

    print("\nSELFTEST", "OK" if ok else "GAGAL")
    return 0 if ok else 1


# ---------------------------------------------------------------- CLI
def run_session(folder, out=None):
    med = np.load(os.path.join(folder, "depth_median.npy"))
    K = np.load(os.path.join(folder, "K.npy"))
    feats, info = compute_features(med, K)
    print(json.dumps(info, indent=2))
    for k in ("h", "theta", "kappa", "roughness"):
        v = feats[k][np.isfinite(feats[k])]
        if len(v):
            print(f"{k:9s} p50={np.median(v):.4g} p95={np.percentile(v, 95):.4g} "
                  f"max={v.max():.4g}")
    if out:
        np.savez_compressed(out, **{k: v.astype(np.float32) for k, v in feats.items()},
                            info=json.dumps(info))
        print("simpan:", out)
    return feats, info


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--session", help="folder sesi capture (depth_median.npy + K.npy)")
    ap.add_argument("--out", help="simpan fitur ke .npz")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.session:
        run_session(a.session, a.out)
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
