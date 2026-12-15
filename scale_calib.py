"""Kalibrasi skala (E2): jarak 3D dua titik vs panjang fisik diketahui.

Pakai depth_median + intrinsik K. Dua titik bisa diklik di rgb.png,
atau diberikan lewat --p1/--p2 (format "u,v").

Contoh:
    python scale_calib.py --folder data/ref_100mm --length-mm 100
    python scale_calib.py --folder X --length-mm 297 --p1 100,200 --p2 700,200

Skala s = L_fisik / L_ukur. Galat panjang relatif = L_ukur/L_fisik - 1.
"""
import argparse
import os

import numpy as np


def load(folder):
    depth = np.load(os.path.join(folder, "depth_median.npy")).astype(np.float32)  # meter, NaN invalid
    K = np.load(os.path.join(folder, "K.npy"))
    return depth, K


def z_at(depth, u, v, win=6):
    """Kedalaman di (u,v); kalau NaN cari piksel valid terdekat dalam win."""
    h, w = depth.shape
    if 0 <= v < h and 0 <= u < w and np.isfinite(depth[v, u]):
        return float(depth[v, u])
    best = None
    for dv in range(-win, win + 1):
        for du in range(-win, win + 1):
            vv, uu = v + dv, u + du
            if 0 <= vv < h and 0 <= uu < w and np.isfinite(depth[vv, uu]):
                d2 = du * du + dv * dv
                if best is None or d2 < best[0]:
                    best = (d2, float(depth[vv, uu]))
    return None if best is None else best[1]


def backproject(u, v, z, K):
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
    X = (u - cx) * z / fx
    Y = (v - cy) * z / fy
    return np.array([X, Y, z], dtype=np.float64)


def pick_points(folder):
    import cv2

    img = cv2.imread(os.path.join(folder, "rgb.png"))
    if img is None:
        raise SystemExit("rgb.png tidak ada; pakai --p1/--p2")
    pts = []
    print("Klik 2 titik pada objek, lalu tekan ENTER.")

    def cb(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN and len(pts) < 2:
            pts.append((x, y))
            cv2.circle(img, (x, y), 5, (0, 0, 255), -1)

    cv2.imshow("klik 2 titik", img)
    cv2.setMouseCallback("klik 2 titik", cb)
    while True:
        cv2.imshow("klik 2 titik", img)
        if cv2.waitKey(20) & 0xFF in (13, 27) or len(pts) == 2:
            break
    cv2.destroyAllWindows()
    if len(pts) < 2:
        raise SystemExit("kurang dari 2 titik")
    return pts[0], pts[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folder", required=True)
    ap.add_argument("--length-mm", type=float, required=True)
    ap.add_argument("--p1")
    ap.add_argument("--p2")
    a = ap.parse_args()

    depth, K = load(a.folder)
    if a.p1 and a.p2:
        u1, v1 = map(int, a.p1.split(","))
        u2, v2 = map(int, a.p2.split(","))
    else:
        (u1, v1), (u2, v2) = pick_points(a.folder)

    z1, z2 = z_at(depth, u1, v1), z_at(depth, u2, v2)
    if z1 is None or z2 is None:
        raise SystemExit("kedalaman tidak valid di titik yang dipilih")
    P1, P2 = backproject(u1, v1, z1, K), backproject(u2, v2, z2, K)
    L_meas_mm = float(np.linalg.norm(P1 - P2)) * 1000.0
    s = a.length_mm / L_meas_mm
    err = L_meas_mm / a.length_mm - 1.0

    print(f"titik1=({u1},{v1}) z={z1*1000:.1f}mm  titik2=({u2},{v2}) z={z2*1000:.1f}mm")
    print(f"L_ukur = {L_meas_mm:.2f} mm   L_fisik = {a.length_mm:.2f} mm")
    print(f"skala s = {s:.4f}   galat panjang = {err*100:+.2f}%")
    print(f"implikasi volume (s^3) = {(s**3 - 1)*100:+.2f}%")


if __name__ == "__main__":
    main()
