"""Akuisisi OAK-D Pro: simpan depth map (median N frame) + intrinsics + .ply.

Contoh:
    python capture.py --out data/lubang01 --frames 30 --ir on
    python capture.py --out data/pilot_ir_off --frames 10 --ir off --distance 1.0

Hasil per folder:
    depth_median.npy   (H,W) float32 meter, NaN = tidak valid
    depth_std.npy      (H,W) float32 mm, sebaran antar-frame (metrik kualitas)
    depth_frames.npy   (N,H,W) uint16 mm, frame mentah untuk uji agregasi
    rgb.png            frame RGB acuan
    meta.json          K, socket, fps, ir, jarak, timestamp
    cloud.ply          point cloud dari depth median
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime

import numpy as np

import depthai as dai

RGB = dai.CameraBoardSocket.CAM_A
LEFT = dai.CameraBoardSocket.CAM_B
RIGHT = dai.CameraBoardSocket.CAM_C
STEREO_SIZE = (640, 400)
RGB_SIZE = (1280, 720)


def set_ir(device, mode):
    """IR dot projector: on/off. Intensitas 0 = mati."""
    try:
        device.setIrLaserDotProjectorIntensity(800 if mode == "on" else 0)
    except Exception as e:  # firmware/versi berbeda
        print(f"[warn] set IR gagal ({e}); cek manual di DepthAI Viewer")


def build_pipeline(fps):
    p = dai.Pipeline()
    platform = p.getDefaultDevice().getPlatform()
    cam_rgb = p.create(dai.node.Camera).build(RGB)
    left = p.create(dai.node.Camera).build(LEFT)
    right = p.create(dai.node.Camera).build(RIGHT)
    stereo = p.create(dai.node.StereoDepth)

    rgb_out = cam_rgb.requestOutput(size=RGB_SIZE, fps=fps)
    left.requestOutput(size=STEREO_SIZE, fps=fps).link(stereo.left)
    right.requestOutput(size=STEREO_SIZE, fps=fps).link(stereo.right)

    if platform == dai.Platform.RVC4:
        align = p.create(dai.node.ImageAlign)
        stereo.depth.link(align.input)
        rgb_out.link(align.inputAlignTo)
        depth_out = align.outputAligned
    else:
        rgb_out.link(stereo.inputAlignTo)  # align di dalam StereoDepth
        depth_out = stereo.depth
    return p, depth_out, rgb_out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", type=int, default=30)
    ap.add_argument("--fps", type=float, default=15.0)
    ap.add_argument("--ir", choices=["on", "off"], default="on")
    ap.add_argument("--distance", type=float, help="jarak kamera-lubang (m), catat manual")
    ap.add_argument("--note", default="")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    p, depth_out, rgb_out = build_pipeline(a.fps)
    dq = depth_out.createOutputQueue(maxSize=8, blocking=False)
    rq = rgb_out.createOutputQueue(maxSize=4, blocking=False)
    frames, rgb = [], None

    with p:
        p.start()
        set_ir(p.getDefaultDevice(), a.ir)
        time.sleep(2.0)  # biarkan auto-exposure & stereo settle
        t0 = time.time()
        while len(frames) < a.frames:
            d = dq.tryGet()
            if d is not None:
                frames.append(np.array(d.getFrame(), dtype=np.uint16, copy=True))
            if rgb is None:
                r = rq.tryGet()
                if r is not None:
                    rgb = r.getCvFrame()
            if time.time() - t0 > 30:
                raise SystemExit(f"timeout: hanya {len(frames)} frame")
        calib = p.getDefaultDevice().readCalibration()
        K = calib.getCameraIntrinsics(RGB, RGB_SIZE[0], RGB_SIZE[1], keepAspectRatio=True)

    stack = np.stack(frames)                        # (N,H,W) mm
    mm = stack.astype(np.float32)
    mm[mm == 0] = np.nan
    med = np.nanmedian(mm, axis=0)                  # mm
    std = np.nanstd(mm, axis=0)

    np.save(os.path.join(a.out, "depth_frames.npy"), stack)
    np.save(os.path.join(a.out, "depth_median.npy"), med / 1000.0)
    np.save(os.path.join(a.out, "depth_std.npy"), std)
    np.save(os.path.join(a.out, "K.npy"), np.array(K))
    if rgb is not None:
        import cv2

        cv2.imwrite(os.path.join(a.out, "rgb.png"), rgb)

    K = np.array(K)
    meta = dict(frames=len(frames), fps=a.fps, ir=a.ir, distance_m=a.distance,
                note=a.note, socket=str(RGB), size=RGB_SIZE,
                fx=float(K[0][0]), fy=float(K[1][1]), cx=float(K[0][2]), cy=float(K[1][2]),
                valid_ratio=float(np.isfinite(med).mean()),
                depth_median_mm=float(np.nanmedian(med)),
                std_median_mm=float(np.nanmedian(std)),
                timestamp=datetime.now().isoformat(timespec="seconds"))
    with open(os.path.join(a.out, "meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    # point cloud dari depth median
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