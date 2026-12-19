"""Pipeline estimasi dimensi & volume lubang jalan dari point cloud OAK-D Lite.

Alur: depth map -> point cloud -> pra-proses -> bidang referensi (RANSAC 2 pass)
-> ROI lubang -> dimensi (OBB 2D) -> volume (grid integration) -> evaluasi.

Contoh:
    python pothole.py --selftest          # uji sintetis, volume analitik diketahui
    python pothole.py --ply data/lubang1.ply --gt-volume 512.0 --gt-length 180 \
        --gt-width 145 --gt-depth 32
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, asdict

import numpy as np
from scipy import ndimage
from scipy.interpolate import griddata
from scipy.spatial import ConvexHull

DEFAULTS = dict(
    voxel=0.005,        # m
    sor_k=20,
    sor_std=2.0,
    ransac_thresh=0.005,
    ransac_n=3,
    ransac_iters=2000,
    t_hole=0.005,       # ambang kedalaman untuk definisi batas lubang
    cell=0.002,         # resolusi grid integrasi
    min_hole_pts=50,
    ring_max_factor=3.0,  # annulus refit: <= 3x diameter lubang
)


# ---------------------------------------------------------------- point cloud
def pointcloud_from_depth(depth_m, fx, fy, cx, cy, max_range=3.0, min_range=0.1):
    """Depth map (HxW, meter, 0 = invalid) -> point cloud kamera (Nx3)."""
    h, w = depth_m.shape
    ys, xs = np.mgrid[0:h, 0:w]
    z = depth_m.astype(np.float64)
    if np.isnan(z).any():  # OAK memberi NaN untuk piksel tak valid
        z = np.nan_to_num(z, nan=0.0)
    valid = (z > min_range) & (z < max_range)
    z = z[valid]
    x = (xs[valid] - cx) * z / fx
    y = (ys[valid] - cy) * z / fy
    return np.column_stack([x, y, z])


def crop_working_range(depth_m, lo=0.90, hi=1.10, trim=0.03):
    """Batasi depth map ke +-10% jarak median dan buang 3% tepi frame.

    Kolom tepi OAK sering berisi kedalaman jauh/tak valid yang menyambung ROI
    ke seluruh raster; piksel di luar rentang kerja juga memperlebar bidang.
    ponytail: fraksi tetap; ganti dengan ROI manual bila jarak kerja bervariasi.
    """
    d = np.array(depth_m, float)
    valid = np.isfinite(d) & (d > 0.05)
    if not valid.any():
        return d
    zm = float(np.median(d[valid]))
    d[~(valid & (d >= lo * zm) & (d <= hi * zm))] = 0.0
    h, w = d.shape
    tr, tc = int(round(trim * h)), int(round(trim * w))
    if tr:
        d[:tr, :] = 0.0
        d[-tr:, :] = 0.0
    if tc:
        d[:, :tc] = 0.0
        d[:, -tc:] = 0.0
    return d


def project_to_depth(pts, fx, fy, cx, cy, shape):
    """Kebalikan pointcloud_from_depth; untuk uji round-trip intrinsics."""
    h, w = shape
    u = np.rint(pts[:, 0] * fx / pts[:, 2] + cx).astype(int)
    v = np.rint(pts[:, 1] * fy / pts[:, 2] + cy).astype(int)
    ok = (u >= 0) & (u < w) & (v >= 0) & (v < h)
    depth = np.zeros(shape, dtype=np.float64)
    depth[v[ok], u[ok]] = pts[ok, 2]
    return depth


# ---------------------------------------------------------------- pra-proses
def add_sensor_noise(pts, sigma, seed, *, mode="xyz", cam_origin=(0.0, 0.0, 0.7), z0=0.7):
    """Derau sintetis.

    mode="xyz": i.i.d. Gaussian pada XYZ (legacy).
    mode="z2":  derau kedalaman sebanding z^2 (Persamaan 2.3) sepanjang sumbu Z.
                sigma = simpangan baku pada jarak z0; std(z)=sigma*(z/z0)^2.
                z adalah jarak titik ke kamera sepanjang sumbu pandang.
    """
    rng = np.random.default_rng(seed)
    if mode == "xyz":
        return pts + rng.normal(0, sigma, pts.shape)
    if mode == "z2":
        cam = np.asarray(cam_origin, float)
        z = np.clip(cam[2] - pts[:, 2], 1e-6, None)  # jarak kamera -> titik
        std = float(sigma) * (z / float(z0)) ** 2
        out = pts.copy()
        out[:, 2] = out[:, 2] + rng.normal(0.0, std)
        return out
    raise ValueError(f"mode derau tidak dikenal: {mode}")


def preprocess(pts, voxel, sor_k, sor_std):
    """SOR + voxel downsample. Numpy/scipy saja supaya reproducible tanpa Open3D."""
    pts = np.asarray(pts, dtype=np.float64)
    if len(pts) > sor_k + 1:
        from scipy.spatial import cKDTree

        tree = cKDTree(pts)
        d, _ = tree.query(pts, k=min(sor_k, len(pts)))
        md = d.mean(axis=1)
        keep = md <= md.mean() + sor_std * md.std()
        if keep.sum() > 100:
            pts = pts[keep]
    if voxel and voxel > 0:
        keys = np.floor(pts / voxel).astype(np.int64)
        _, idx, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
        # rata-rata titik per voxel (centroid) -> lebih stabil dari first-hit
        out = np.zeros((len(idx), 3))
        cnt = np.bincount(inv, minlength=len(idx)).astype(np.float64)
        for k in range(3):
            out[:, k] = np.bincount(inv, weights=pts[:, k], minlength=len(idx)) / cnt
        pts = out
    return pts


# ---------------------------------------------------------------- RANSAC plane
def _plane_from_3(p):
    n = np.cross(p[1] - p[0], p[2] - p[0])
    ln = np.linalg.norm(n)
    if ln < 1e-12:
        return None
    n = n / ln
    return n, -n @ p[0]


def _plane_dist(pts, plane):
    n, d = plane
    return pts @ n + d


def fit_plane_ransac(pts, thresh, n_iter=2000, rng=None):
    rng = rng or np.random.default_rng(0)
    if len(pts) < 3:
        return None, np.zeros(0, bool), {}
    best, best_cnt = None, 0
    for _ in range(n_iter):
        idx = rng.choice(len(pts), 3, replace=False)
        pl = _plane_from_3(pts[idx])
        if pl is None:
            continue
        cnt = (np.abs(_plane_dist(pts, pl)) < thresh).sum()
        if cnt > best_cnt:
            best, best_cnt = pl, cnt
    if best is None:
        return None, np.zeros(len(pts), bool), {}
    inl = np.abs(_plane_dist(pts, best)) < thresh
    best = _refit(pts[inl])  # least squares pada inlier
    inl = np.abs(_plane_dist(pts, best)) < thresh
    resid = _plane_dist(pts[inl], best)
    diag = dict(rms=float(np.sqrt((resid ** 2).mean())), inlier_ratio=float(inl.mean()))
    return best, inl, diag


def _refit(pts):
    c = pts.mean(axis=0)
    _, _, vh = np.linalg.svd(pts - c, full_matrices=False)
    n = vh[-1]
    return n, -n @ c


def _orient_cavity(plane, pts, thresh, view_origin=None):
    """Paksa arah normal: cekungan (lubang) harus bernilai jarak negatif.

    SVD/RANSAC memberi tanda normal sembarang. Dua aturan, berurutan:

    1. `view_origin` (posisi kamera, default None): kamera selalu di atas jalan,
       jadi origin harus berada di sisi positif bidang. Deterministik, tidak
       bergantung `thresh`. Ini aturan utama untuk data kamera.
    2. Fallback ekor distribusi `|d| > 3*thresh`: hanya untuk cloud tanpa pose
       (mis. PLY). Gagal bila kedalaman lubang < 3*thresh (ekor kosong -> tanda
       normal tetap acak).
    """
    n, d0 = plane
    if view_origin is not None:
        o = np.asarray(view_origin, float)
        s = float(n @ o + d0)
        if abs(s) > 1e-9:
            return (-n, -d0) if s < 0 else plane
    dist = pts @ n + d0
    tail = np.abs(dist) > 3 * thresh
    if tail.sum() < 10:
        return plane
    return (-n, -d0) if (dist[tail] > 0).mean() > 0.5 else plane


def fit_reference_plane(pts, thresh, t_hole, ring_factor, rng=None, view_origin=None):
    """Dua pass: plane global, lalu refit hanya pada jalan utuh dekat lubang.

    Pass 2 membuang titik dengan d < -t_hole (dalam cekungan) agar bidang tidak
    tertarik ke bawah, dan membatasi ke annulus <= ring_factor x diameter lubang.
    """
    plane, inl, diag = fit_plane_ransac(pts, thresh, rng=rng)
    if plane is None:
        return None, inl, diag
    plane = _orient_cavity(plane, pts, thresh, view_origin)
    d = _plane_dist(pts, plane)
    hole = d < -t_hole

    # pusat & skala lubang dari komponen terbesar (di koordinat bidang, bukan xy)
    _, e1, e2 = _basis(plane)
    uv_all = np.column_stack([pts @ e1, pts @ e2])
    if hole.sum() >= 10:
        crop_uv = uv_all[hole]
        center_uv = crop_uv.mean(axis=0)
        diam = float(np.ptp(crop_uv, axis=0).max())
        center = pts[hole].mean(axis=0)
    else:
        center = pts[inl].mean(axis=0)
        center_uv = uv_all[inl].mean(axis=0)
        diam = float(np.ptp(uv_all, axis=0).max())
    r = np.linalg.norm(uv_all - center_uv, axis=1)
    ring = r <= max(ring_factor * diam, 2 * thresh)

    sel = inl & (~hole) & ring
    if sel.sum() >= 50:
        plane = _orient_cavity(_refit(pts[sel]), pts, thresh, view_origin)
        d = _plane_dist(pts, plane)
        hole = d < -t_hole
        sel = (np.abs(d) < thresh) & (~hole) & ring
        diag = dict(diag or {})
        diag.update(
            rms=float(np.sqrt((d[sel] ** 2).mean())),
            inlier_ratio=float(sel.mean()),
            pass2=True,
            center=[float(x) for x in center],
            diameter=float(diam),
        )

    # kontaminasi: fraksi inlier bidang yang berada di dalam footprint lubang
    contamin = float("nan")
    if hole.sum() >= 10 and sel.sum() >= 10:
        _, e1, e2 = _basis(plane)
        uv = np.column_stack([pts @ e1, pts @ e2])
        try:
            contamin = float(_hull_inside(uv[hole], uv[sel]).mean())
        except Exception:
            pass
    diag["contamin"] = contamin
    return plane, sel, diag


def _basis(plane):
    """Basis ortonormal pada bidang referensi: (n, e1, e2)."""
    n = plane[0]
    a = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = np.cross(n, a); e1 /= np.linalg.norm(e1)
    e2 = np.cross(n, e1)
    return n, e1, e2


def _hull_inside(hull_uv, query_uv, eps=1e-12):
    """Uji titik di dalam convex hull 2D lewat persamaan setengah bidang."""
    hull = ConvexHull(hull_uv)
    inside = np.ones(len(query_uv), dtype=bool)
    for k in range(len(hull.equations)):
        inside &= query_uv @ hull.equations[k, :2] + hull.equations[k, 2] <= eps
    return inside


# ---------------------------------------------------------------- raster
def raster_depth(pts, plane, cell):
    """Rasterisasi kedalaman (m, positif = di bawah bidang) pada bidang referensi.

    Sel tanpa titik diisi nilai sel terdekat supaya bidang kedalaman kontinu;
    segmentasi & integrasi berjalan di raster ini, bukan pada titik mentah yang
    jarang (mencegah ROI pecah saat cell < jarak antar titik).
    """
    _, e1, e2 = _basis(plane)
    uv = np.column_stack([pts @ e1, pts @ e2])
    d = -_plane_dist(pts, plane)
    org = uv.min(axis=0) - cell
    ij = np.floor((uv - org) / cell).astype(np.int64)
    shape = tuple(ij.max(axis=0) + 2)
    acc = np.zeros(shape); cnt = np.zeros(shape)
    np.add.at(acc, (ij[:, 0], ij[:, 1]), d)
    np.add.at(cnt, (ij[:, 0], ij[:, 1]), 1.0)
    field = np.divide(acc, cnt, out=np.zeros(shape), where=cnt > 0)
    occ = cnt > 0
    if occ.any() and (~occ).any():
        ind = ndimage.distance_transform_edt(~occ, return_distances=False,
                                            return_indices=True)
        field = np.where(occ, field, field[tuple(ind)])
    ii, jj = np.mgrid[0:shape[0], 0:shape[1]]
    centers = org + (np.stack([ii, jj], axis=-1) + 0.5) * cell
    return field, occ, centers, e1, e2


def fill_linear(field, occ):
    """R3 (pembanding): interpolasi linear pada pusat sel berdata.

    Berbeda dari R2 yang menyalin satu donor utuh, R3 merata-ratakan tetangga
    sehingga bisa halus tapi ikut "menyeret" nilai pinggir ke tengah.
    Sel di luar convex hull sel berdata tetap NaN (tidak diekstrapolasi);
    pemanggil yang memutuskan cara menghitungnya.
    """
    ii, jj = np.mgrid[0:field.shape[0], 0:field.shape[1]]
    out = np.full(field.shape, np.nan)
    n = int(occ.sum())
    if n >= 3:
        xy = np.column_stack([ii[occ], jj[occ]]).astype(float)
        out = griddata(xy, field[occ], (ii.astype(float), jj.astype(float)),
                       method="linear")
    return out


def hole_roi(field, t_hole):
    """ROI lubang = komponen terhubung terbesar dari field > t_hole (isi lubang)."""
    deep = field > t_hole
    lab, n = ndimage.label(deep, structure=np.ones((3, 3)))
    if n == 0:
        return np.zeros_like(deep)
    sizes = ndimage.sum(deep, lab, range(1, n + 1))
    roi = ndimage.binary_fill_holes(lab == int(np.argmax(sizes)) + 1)
    return roi


def obb_2d(uv_pts):
    """Panjang/lebar = sisi min-area rectangle dari convex hull (rotating calipers)."""
    if len(uv_pts) < 3:
        return 0.0, 0.0, 0.0
    try:
        hull = uv_pts[ConvexHull(uv_pts).vertices]
    except Exception:
        return 0.0, 0.0, 0.0
    best = (np.inf, 0.0, 0.0, 0.0)
    for i in range(len(hull)):
        p, q = hull[i], hull[(i + 1) % len(hull)]
        ang = np.arctan2(q[1] - p[1], q[0] - p[0])
        c, s = np.cos(-ang), np.sin(-ang)
        rot = hull @ np.array([[c, -s], [s, c]]).T
        w, h = np.ptp(rot[:, 0]), np.ptp(rot[:, 1])
        if w * h < best[0]:
            best = (w * h, max(w, h), min(w, h), ang)
    return best[1], best[2], best[3]


# ---------------------------------------------------------------- pipeline
@dataclass
class Result:
    length: float
    width: float
    max_depth: float
    volume: float
    coverage: float
    n_pts_in: int
    n_cells_hole: int
    plane_rms: float
    contamin: float


def measure(pts, view_origin=(0.0, 0.0, 0.0), **kw):
    """Estimasi L/W/kedalaman/volume satu lubang. Satuan SI (m, m3).

    `view_origin` = posisi kamera di kerangka point cloud. Default (0,0,0) =
    cloud sudah di kerangka kamera (kasus lapangan). Data sintetis yang dibangun
    di kerangka jalan harus memanggil `view_origin=(0, 0, +jarak)`.
    """
    p = {**DEFAULTS, **kw}
    pts = preprocess(np.asarray(pts, float), p["voxel"], p["sor_k"], p["sor_std"])
    plane, inl, diag = fit_reference_plane(
        pts, p["ransac_thresh"], p["t_hole"], p["ring_max_factor"],
        view_origin=view_origin)
    if plane is None:
        raise RuntimeError("plane fit gagal")
    field, occ, centers, _, _ = raster_depth(pts, plane, p["cell"])
    roi = hole_roi(field, p["t_hole"])
    ncells = int(roi.sum())
    if ncells < 5:
        raise RuntimeError(f"ROI lubang terlalu kecil ({ncells} sel)")
    L, W, _ = obb_2d(centers[roi])
    depth = np.where(roi, np.clip(field, 0.0, None), 0.0)
    vol = float(depth.sum() * p["cell"] ** 2)
    cov = float(occ[roi].mean())
    maxd = float(field[roi].max())
    return Result(L, W, maxd, vol, cov, len(pts), ncells,
                  float(diag.get("rms", np.nan)), float(diag.get("contamin", np.nan)))


# ---------------------------------------------------------------- OFAT sweep
def sweep(pts, param, values, **kw):
    """OFAT: ubah satu parameter, lainnya tetap. Return baris siap-CSV."""
    base = measure(pts, **kw)
    rows = []
    for v in values:
        try:
            r = measure(pts, **{**kw, param: v})
            rows.append(dict(param=param, value=v, length=r.length, width=r.width,
                             max_depth=r.max_depth, volume=r.volume,
                             coverage=r.coverage, plane_rms=r.plane_rms,
                             dvol_vs_base=r.volume - base.volume,
                             rel_vs_base=(r.volume - base.volume) / base.volume,
                             err=None))
        except RuntimeError as e:
            rows.append(dict(param=param, value=v, length=np.nan, width=np.nan,
                             max_depth=np.nan, volume=np.nan, coverage=np.nan,
                             plane_rms=np.nan, dvol_vs_base=np.nan,
                             rel_vs_base=np.nan, err=str(e)))
    return rows


# ---------------------------------------------------------------- metrik
def metrics(est, gt):
    """est, gt: array (N,). MAE/RMSE/bias + MAPE (hanya bila GT jauh dari nol)."""
    est, gt = np.asarray(est, float), np.asarray(gt, float)
    err = est - gt
    out = dict(mae=float(np.abs(err).mean()), rmse=float(np.sqrt((err ** 2).mean())),
               bias=float(err.mean()), n=int(len(err)),
               rel=float(np.abs(err / gt).mean()))
    out["mape"] = out["rel"] * 100 if np.all(np.abs(gt) > 0.05 * np.abs(gt).mean()) else None
    return out


# ---------------------------------------------------------------- selftest
def spheroidal_cap(a, h):
    """Pothole uji = tutup bola: radius bukaan a, kedalaman h. Volume analitik."""
    R = (a * a + h * h) / (2 * h)
    return np.pi * h * h * (3 * R - h) / 3, R


def synth_pothole(a=0.05, h=0.04, noise=0.001, n_road=60000, seed=0, noise_mode="xyz", z0=0.7, cam_origin=(0.0, 0.0, 0.7)):
    """Titik jalan planar + tutup bola (cekung ke bawah), noise Gaussian."""
    rng = np.random.default_rng(seed)
    _, R = spheroidal_cap(a, h)
    r = a * np.sqrt(rng.random(12000))
    th = rng.random(12000) * 2 * np.pi
    x, y = r * np.cos(th), r * np.sin(th)
    z = -(np.sqrt(R * R - r * r) - (R - h))  # permukaan cekung, tepi di z=0
    bowl = np.column_stack([x, y, z])
    ext = 0.35
    road = np.column_stack([rng.uniform(-ext, ext, n_road), rng.uniform(-ext, ext, n_road),
                            np.zeros(n_road)])
    d = np.hypot(road[:, 0], road[:, 1])
    road = road[d > a]  # jalan utuh saja (tepi lubang tajam seperti aspal pecah)
    pts = np.vstack([road, bowl])
    return add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=cam_origin, z0=z0)


def selftest():
    ok = True

    def check(name, cond, info=""):
        nonlocal ok
        ok &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {name} {info}")

    # 1. intrinsics round-trip
    H, W = 60, 80
    fx = fy = 400.0
    cx, cy = 40.0, 30.0
    depth = np.full((H, W), 1.0)
    depth[5:10, 5:10] = 0
    pc = pointcloud_from_depth(depth, fx, fy, cx, cy)
    back = project_to_depth(pc, fx, fy, cx, cy, (H, W))
    check("depth<->cloud round-trip", np.allclose(back[back > 0], 1.0, atol=1e-9),
          f"n={len(pc)}")

    v_true, _ = spheroidal_cap(0.05, 0.04)
    print(f"      volume analitik = {v_true*1e6:.1f} cm3")

    # 2. plane recovery
    pts = synth_pothole()
    CAM = (0.0, 0.0, 1.5)   # kamera di atas bidang jalan (kerangka sintetis)
    p2 = preprocess(pts, 0.005, 20, 2.0)
    plane, inl, diag = fit_reference_plane(p2, 0.005, 0.005, 3.0, view_origin=CAM)
    check("normal bidang < 2 deg", np.degrees(np.arccos(abs(plane[0][2]))) < 2.0,
          f"n={plane[0].round(4)}, rms={diag['rms']*1000:.2f} mm")
    check("kontaminasi inlier < 5%", diag.get("contamin", 1) < 0.05,
          f"{diag.get('contamin', float('nan'))*100:.1f}%")

    # 3. dimensi + volume
    r = measure(pts, view_origin=CAM)
    check("kedalaman maks 40 mm +-10%", abs(r.max_depth - 0.04) < 0.004,
          f"{r.max_depth*1000:.1f} mm")
    check("diameter OBB ~100 mm +-8%", abs(r.length - 0.10) < 0.008,
          f"L={r.length*1000:.1f} W={r.width*1000:.1f} mm")
    check("volume +-8%", abs(r.volume - v_true) / v_true < 0.08,
          f"{r.volume*1e6:.1f} cm3 (err {100*(r.volume-v_true)/v_true:+.1f}%), "
          f"cov={r.coverage*100:.0f}%, cells={r.n_cells_hole}")

    # 4. sensitivitas: volume vs grid (harus relatif stabil, tidak monoton salah)
    vols = {}
    for cell in (0.002, 0.005, 0.010):
        vols[cell] = measure(pts, cell=cell, view_origin=CAM).volume
    spread = (max(vols.values()) - min(vols.values())) / v_true
    check("sebaran volume antar grid < 10%", spread < 0.10,
          " ".join(f"{k*1000:.0f}mm:{v*1e6:.0f}" for k, v in vols.items()))

    # 5. REGRESI: lubang lebih dangkal dari 3*tau (mode gagal aturan ekor lama)
    shallow = synth_pothole(a=0.075, h=0.010)
    v_sh, _ = spheroidal_cap(0.075, 0.010)
    r_s = measure(shallow, view_origin=CAM)
    check("lubang 10 mm < 3*tau: volume positif", r_s.volume > 0,
          f"{r_s.volume*1e6:.1f} cm3")
    check("lubang 10 mm < 3*tau: error < 35%",
          abs(r_s.volume - v_sh) / v_sh < 0.35,
          f"err {100*(r_s.volume-v_sh)/v_sh:+.1f}%")

    # 5b. orientasi pose kamera: kamera di atas vs cloud dicerminkan + kamera di bawah
    mirrored = pts * np.array([1.0, 1.0, -1.0])
    r_m = measure(mirrored, view_origin=(0.0, 0.0, -1.5))
    check("pose kamera: mirror + kamera dicerminkan, volume sama",
          abs(r_m.volume - r.volume) / r.volume < 0.02,
          f"{r_m.volume*1e6:.1f} vs {r.volume*1e6:.1f} cm3")

    # 6. voxel size: detail hilang saat voxel besar (boleh gagal deteksi = degradasi)
    try:
        v_big = measure(pts, voxel=0.02, view_origin=CAM).volume
        dev = abs(v_big - v_true) / v_true
        msg = f"{v_big*1e6:.1f} cm3 (err {100*(v_big-v_true)/v_true:+.1f}%)"
    except RuntimeError as e:
        dev, msg = 1.0, f"ROI hilang: {e}"
    check("voxel 20 mm mendegradasi hasil", dev > 0.02, msg)

    # 6. metrik
    m = metrics([1.0, 2.0, 3.0], [1.1, 1.9, 3.3])
    check("metrics MAE/bias", abs(m["mae"] - 0.1666667) < 1e-6 and abs(m["bias"] + 0.1) < 1e-6,
          json.dumps({k: round(v, 3) for k, v in m.items() if v is not None}))

    print("\nSELFTEST", "OK" if ok else "GAGAL")
    return 0 if ok else 1


# ---------------------------------------------------------------- CLI
def load_ply(path):
    import open3d as o3d

    pc = o3d.io.read_point_cloud(path)
    return np.asarray(pc.points)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--write-synth", help="tulis PLY sintetis (volume analitik 190.6 cm3)")
    ap.add_argument("--ply")
    ap.add_argument("--gt-volume", type=float, help="cm3")
    ap.add_argument("--gt-length", type=float, help="mm")
    ap.add_argument("--gt-width", type=float, help="mm")
    ap.add_argument("--gt-depth", type=float, help="mm")
    ap.add_argument("--voxel", type=float, default=DEFAULTS["voxel"])
    ap.add_argument("--cell", type=float, default=DEFAULTS["cell"])
    ap.add_argument("--ransac-thresh", type=float, default=DEFAULTS["ransac_thresh"])
    ap.add_argument("--sweep", help="param: nilai1,nilai2,... (mis. cell:0.002,0.005,0.01)")
    ap.add_argument("--csv", help="tulis hasil sweep ke file CSV")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()

    if a.write_synth:
        import os

        import open3d as o3d

        pts = synth_pothole()
        os.makedirs(os.path.dirname(os.path.abspath(a.write_synth)), exist_ok=True)
        pc = o3d.geometry.PointCloud()
        pc.points = o3d.utility.Vector3dVector(pts)
        o3d.io.write_point_cloud(a.write_synth, pc, write_ascii=False)
        v, _ = spheroidal_cap(0.05, 0.04)
        print(f"{a.write_synth}: {len(pts)} titik, volume analitik {v*1e6:.1f} cm3, "
              f"GT L=W=100 mm, depth=40 mm")
        return 0
    if not a.ply:
        ap.print_help()
        return 2
    pts = load_ply(a.ply)
    kw = dict(voxel=a.voxel, cell=a.cell, ransac_thresh=a.ransac_thresh)

    if a.sweep:
        name, vals = a.sweep.split(":", 1)
        name = {"voxel": "voxel", "cell": "cell",
                "ransac_thresh": "ransac_thresh"}.get(name.strip(), name.strip())
        values = [float(x) for x in vals.split(",")]
        rows = sweep(pts, name, values, **kw)
        for r in rows:  # error vs GT (bila ada) supaya tiap baris terhubung ke metrik master
            r["err_vs_gt"] = (abs(r["volume"] * 1e6 - a.gt_volume) / a.gt_volume
                              if a.gt_volume and np.isfinite(r["volume"]) else np.nan)
        keys = list(rows[0])
        if a.csv:
            import csv

            with open(a.csv, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=keys)
                w.writeheader()
                w.writerows(rows)
            print(f"tulis {len(rows)} baris -> {a.csv}")
        else:
            print(",".join(keys))
            for r in rows:
                print(",".join(f"{r[k]:.6g}" if isinstance(r[k], float) else str(r[k])
                               for k in keys))
        return 0

    r = measure(pts, **kw)
    out = {"est": {k: round(v, 6) for k, v in asdict(r).items()}}
    if a.gt_volume:
        out["metrics_volume"] = metrics([r.volume * 1e6], [a.gt_volume])
    for name, gt, key, scale in (("length", a.gt_length, "length", 1e3),
                                 ("width", a.gt_width, "width", 1e3),
                                 ("depth", a.gt_depth, "max_depth", 1e3)):
        if gt:
            out[f"metrics_{name}"] = metrics([getattr(r, key) * scale], [gt])
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
