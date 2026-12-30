"""Akuisisi OAK-D Lite: simpan depth mentah + median + intrinsics + .ply.

Status: **S2 — sudah jalan pada perangkat 14 Des 2026** (6 sesi E2, 3 sah 3
ditandai `invalid`). Gerbang mutu `quality_gate()` menolak sesi dengan *drift* di atas
`max(3 sigma, 5 mm)`.

OAK-D Lite = stereo **pasif** (tanpa dot projector / IR). Tidak ada opsi IR on/off.
Konfigurasi stereo dibekukan di `config/acquisition-2026-12-03.json` dan disalin ke
folder keluaran supaya hasil bisa direproduksi.

Contoh:
    python capture.py --out data/flat_1m_01 --frames 30 --distance 1.0
    python capture.py --out data/lubang01 --frames 30 --distance 0.7 --note "aspal kering"

Hasil per folder:
    depth_frames.npy   (N,H,W) uint16 mm, frame mentah (tanpa filter temporal)
    depth_median.npy   (H,W) float32 meter, NaN = tidak valid
    depth_std.npy      (H,W) float32 mm, sebaran antar-frame
    K.npy              intrinsics 3x3 untuk stream yang dipakai
    config.json        salinan konfigurasi akuisisi yang dibekukan
    meta.json          jarak, fps, valid_ratio, timestamp, commit
    cloud.ply          point cloud dari depth median
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from datetime import datetime

import numpy as np

DEFAULT_CONFIG = os.path.join("config", "acquisition-2026-12-03.json")

# Gerbang mutu, dikalibrasi dari E2 2026-12-14 (6 run).
# Drift sah: 0-15 mm (sebanding derau 1,6-5,4 mm). Drift rusak: 159 mm.
# Aturan: tolak bila |drift| > max(3*sigma, DRIFT_FLOOR_MM). Skala-relatif,
# supaya tidak ikut membesar saat jarak bertambah (sigma ~ z^2).
DRIFT_SIGMA_FACTOR = 3.0
DRIFT_FLOOR_MM = 5.0
TILT_WARN_DEG = 8.0    # kemiringan sumbu optik terhadap bidang; catat, bukan tolak


def load_config(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def quality_gate(stack_mm, K):
    """Drift kamera dan kemiringan bidang. Mengembalikan dict untuk meta.json.

    drift_mm  = median pusat frame terakhir - pertama (tanda: + berarti menjauh).
    sigma_mm  = simpangan baku antar-frame piksel pusat; pembanding drift.
    tilt_deg  = sudut sumbu optik terhadap bidang hasil regresi linear.
    distance_axis_m = jarak kamera-bidang pada sumbu optik (bukan tape diagonal).
    """
    n, h, w = stack_mm.shape
    cy, cx = h // 2, w // 2
    s = min(120, h // 4, w // 4)
    central = stack_mm[:, cy - s:cy + s, cx - s:cx + s]
    per_frame = np.array([np.nanmedian(f) for f in central], dtype=np.float64)
    drift = float(per_frame[-1] - per_frame[0])
    sigma = float(np.nanmedian(np.nanstd(central, axis=0)))

    med = np.nanmedian(stack_mm, axis=0)
    fx, fy, cx0, cy0 = float(K[0][0]), float(K[1][1]), float(K[0][2]), float(K[1][2])
    vv, uu = np.mgrid[0:h, 0:w]
    ok = np.isfinite(med) & (med > 200) & (med < 2500)
    sel = np.zeros_like(ok)
    sel[cy - 260:cy + 260, cx - 400:cx + 400] = True
    m = ok & sel
    tilt, dist_axis = float("nan"), float("nan")
    if m.sum() > 1000:
        x = (uu - cx0) * med / fx
        y = (vv - cy0) * med / fy
        A = np.c_[x[m], y[m], np.ones(int(m.sum()))]
        coef, *_ = np.linalg.lstsq(A, med[m], rcond=None)
        tilt = float(np.degrees(np.arctan(np.hypot(coef[0], coef[1]))))
        dist_axis = float(coef[2]) / 1000.0

    return dict(drift_mm=round(drift, 2), sigma_mm=round(sigma, 3),
                tilt_deg=round(tilt, 2), distance_axis_m=round(dist_axis, 4),
                drift_limit_mm=round(max(DRIFT_SIGMA_FACTOR * sigma, DRIFT_FLOOR_MM), 2),
                drift_ok=abs(drift) <= max(DRIFT_SIGMA_FACTOR * sigma, DRIFT_FLOOR_MM),
                tilt_warn=tilt > TILT_WARN_DEG)


def build_pipeline(cfg):
    """Bangun pipeline tanpa menyentuh device (hindari getDefaultDevice sebelum start)."""
    import depthai as dai

    RGB = dai.CameraBoardSocket.CAM_A
    LEFT = dai.CameraBoardSocket.CAM_B
    RIGHT = dai.CameraBoardSocket.CAM_C
    p = dai.Pipeline()
    cam_rgb = p.create(dai.node.Camera).build(RGB)
    left = p.create(dai.node.Camera).build(LEFT)
    right = p.create(dai.node.Camera).build(RIGHT)
    stereo = p.create(dai.node.StereoDepth)

    size = tuple(cfg["stereo_size"])
    fps = float(cfg["fps"])
    rgb_out = cam_rgb.requestOutput(size=tuple(cfg["rgb_size"]), fps=fps)
    left.requestOutput(size=size, fps=fps).link(stereo.left)
    right.requestOutput(size=size, fps=fps).link(stereo.right)

    # DepthAI v3: alignment dilakukan di dalam StereoDepth lewat inputAlignTo.
    rgb_out.link(stereo.inputAlignTo)
    depth_out = stereo.depth

    # Konfigurasi yang memengaruhi noise: dibekukan, bukan diubah per run.
    try:
        stereo.setSubpixel(bool(cfg.get("subpixel", True)))
        stereo.setLeftRightCheck(bool(cfg.get("lr_check", True)))
        stereo.setExtendedDisparity(bool(cfg.get("extended_disparity", False)))
        stereo.setDepthAlign(RGB)
    except Exception as e:  # nama API bisa berbeda antar versi
        print(f"[warn] konfigurasi StereoDepth tidak lengkap ({e}); catat di meta")

    return p, depth_out, rgb_out


def main():
    import depthai as dai

    RGB = dai.CameraBoardSocket.CAM_A
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=30)
    ap.add_argument("--distance", type=float, help="jarak kamera-lubang (m), catat manual")
    ap.add_argument("--config", default=DEFAULT_CONFIG)
    ap.add_argument("--note", default="")
    ap.add_argument("--force", action="store_true",
                    help="simpan juga bila gerbang drift gagal")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    cfg = load_config(a.config)
    cfg["frames"] = a.frames
    p, depth_out, rgb_out = build_pipeline(cfg)
    dq = depth_out.createOutputQueue(maxSize=8, blocking=False)
    rq = rgb_out.createOutputQueue(maxSize=4, blocking=False)
    frames, rgb = [], None

    with p:
        p.start()
        time.sleep(float(cfg.get("settle_s", 2.0)))
        t0 = time.time()
        while len(frames) < a.frames:
            d = dq.tryGet()
            if d is not None:
                frames.append(np.array(d.getFrame(), dtype=np.uint16, copy=True))
            if rgb is None:
                r = rq.tryGet()
                if r is not None:
                    rgb = r.getCvFrame()
            if time.time() - t0 > 60:
                raise SystemExit(f"timeout: hanya {len(frames)} frame")
        calib = p.getDefaultDevice().readCalibration()
        K = calib.getCameraIntrinsics(RGB, cfg["rgb_size"][0], cfg["rgb_size"][1],
                                      keepAspectRatio=True)

    stack = np.stack(frames)                        # (N,H,W) mm
    mm = stack.astype(np.float32)
    mm[mm == 0] = np.nan
    med = np.nanmedian(mm, axis=0)
    std = np.nanstd(mm, axis=0)
    qual = quality_gate(mm, np.array(K))

    if not qual["drift_ok"] and not a.force:
        raise SystemExit(
            f"gerbang drift GAGAL: {qual['drift_mm']} mm > batas "
            f"{qual['drift_limit_mm']} mm. Kamera bergerak. Pasang tripod, ulangi. "
            f"Pakai --force bila sengaja disimpan."
        )
    if qual["tilt_warn"]:
        print(f"[warn] kemiringan {qual['tilt_deg']} derajat > {TILT_WARN_DEG}; "
              f"jarak label akan meleset dari jarak sumbu optik")

    np.save(os.path.join(a.out, "depth_frames.npy"), stack)
    np.save(os.path.join(a.out, "depth_median.npy"), med / 1000.0)
    np.save(os.path.join(a.out, "depth_std.npy"), std)
    np.save(os.path.join(a.out, "K.npy"), np.array(K))
    if rgb is not None:
        import cv2

        cv2.imwrite(os.path.join(a.out, "rgb.png"), rgb)
    with open(os.path.join(a.out, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)

    K = np.array(K)
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"],
                                capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:
        commit = ""
    meta = dict(device="OAK-D Lite", frames=len(frames), fps=cfg["fps"],
                distance_m=a.distance, note=a.note, config=a.config,
                socket=str(RGB), size=cfg["rgb_size"],
                fx=float(K[0][0]), fy=float(K[1][1]),
                cx=float(K[0][2]), cy=float(K[1][2]),
                valid_ratio=float(np.isfinite(med).mean()),
                depth_median_mm=float(np.nanmedian(med)),
                std_median_mm=float(np.nanmedian(std)),
                git_commit=commit,
                timestamp=datetime.now().isoformat(timespec="seconds"),
                **qual)
    with open(os.path.join(a.out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    from pothole import pointcloud_from_depth

    pts = pointcloud_from_depth(med / 1000.0, meta["fx"], meta["fy"], meta["cx"], meta["cy"])
    if len(pts) > 100:
        import open3d as o3d

        pc = o3d.geometry.PointCloud()
        pc.points = o3d.utility.Vector3dVector(pts)
        o3d.io.write_point_cloud(os.path.join(a.out, "cloud.ply"), pc)

    print(json.dumps({k: meta[k] for k in
                      ("frames", "valid_ratio", "depth_median_mm", "std_median_mm")}, indent=2))


if __name__ == "__main__":
    main()
