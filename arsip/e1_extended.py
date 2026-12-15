"""E1 lanjutan: noise sweep + geometri di luar tutup bola + interaksi voxel x cell.

Menjawab tiga pertanyaan penguji:
  Q1  - seberapa buruk pipeline saat noise sensor realistis (5/10/20 mm)?
  Q6  - apakah -0,7% hanya berlaku pada geometri yang dipakai saat debugging?
  Q8  - apakah voxel dan cell berinteraksi (OFAT tidak menangkapnya)?
Output: data/e1_extended.json
"""
from __future__ import annotations

import json
import os

import numpy as np

import pothole as P

EXT = 0.35


def _road(rng, n, keep, tilt=0.0):
    """Titik jalan planar (opsional dimiringkan terhadap sumbu y)."""
    xy = rng.uniform(-EXT, EXT, (n, 2))
    m = keep(xy[:, 0], xy[:, 1])
    xy = xy[m]
    z = xy[:, 1] * np.tan(tilt)
    return np.column_stack([xy, z])


def _tilt(pts, deg):
    """Rotasi terhadap sumbu x (bidang jalan jadi miring)."""
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    R = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    return pts @ R.T


def geom_sphere(a=0.05, h=0.04, noise=0.001, seed=0, tilt=0.0, noise_mode="z2", z0=0.7):
    rng = np.random.default_rng(seed)
    _, R = P.spheroidal_cap(a, h)
    r = a * np.sqrt(rng.random(12000))
    th = rng.random(12000) * 2 * np.pi
    x, y = r * np.cos(th), r * np.sin(th)
    z = -(np.sqrt(R * R - r * r) - (R - h))
    bowl = np.column_stack([x, y, z])
    road = _road(rng, 60000, lambda x, y: np.hypot(x, y) > a)
    pts = np.vstack([road, bowl])
    if tilt:
        pts = _tilt(pts, tilt)
    v = P.spheroidal_cap(a, h)[0]
    return P.add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=(0, 0, z0), z0=z0), v


def geom_cylinder(r=0.05, h=0.04, noise=0.001, seed=1, noise_mode="z2", z0=0.7):
    rng = np.random.default_rng(seed)
    n = 12000
    rr = r * np.sqrt(rng.random(n))
    th = rng.random(n) * 2 * np.pi
    bottom = np.column_stack([rr * np.cos(th), rr * np.sin(th), np.full(n, -h)])
    nw = 4000
    thw = rng.random(nw) * 2 * np.pi
    zw = -h * rng.random(nw)
    wall = np.column_stack([r * np.cos(thw), r * np.sin(thw), zw])
    road = _road(rng, 60000, lambda x, y: np.hypot(x, y) > r)
    pts = np.vstack([road, bottom, wall])
    return P.add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=(0, 0, z0), z0=z0), np.pi * r * r * h


def geom_box(w=0.10, l=0.08, h=0.03, noise=0.001, seed=2, noise_mode="z2", z0=0.7):
    rng = np.random.default_rng(seed)
    n = 12000
    bottom = np.column_stack([rng.uniform(-w / 2, w / 2, n),
                              rng.uniform(-l / 2, l / 2, n), np.full(n, -h)])
    nw = 6000
    side = rng.integers(0, 4, nw)
    t = rng.random(nw)
    z = -h * rng.random(nw)
    x = np.where(side == 0, w / 2, np.where(side == 1, -w / 2, rng.uniform(-w / 2, w / 2, nw)))
    y = np.where(side == 2, l / 2, np.where(side == 3, -l / 2, rng.uniform(-l / 2, l / 2, nw)))
    x = np.where(side < 2, x, x)
    y = np.where(side >= 2, y, y)
    wall = np.column_stack([x, y, z])
    road = _road(rng, 60000,
                 lambda x, y: ~((np.abs(x) <= w / 2) & (np.abs(y) <= l / 2)))
    pts = np.vstack([road, bottom, wall])
    return P.add_sensor_noise(pts, noise, seed + 100000, mode=noise_mode, cam_origin=(0, 0, z0), z0=z0), w * l * h


def run(pts, v_true, **kw):
    try:
        r = P.measure(pts, **kw)
    except RuntimeError as e:
        return {"error": str(e)}
    return dict(v_true=v_true, v=r.volume, err=(r.volume - v_true) / v_true,
                depth=r.max_depth, length=r.length, width=r.width,
                coverage=r.coverage, plane_rms=r.plane_rms, contamin=r.contamin)


def main():
    out = {"noise": [], "geometry": [], "interaction": []}

    print("== Q1 noise sweep (tutup bola a=50 h=40, cell 2 mm) ==")
    for noise_mm in (1, 2, 5, 10, 20):
        pts, v = geom_sphere(noise=noise_mm / 1e3)
        r = run(pts, v)
        r["noise_mm"] = noise_mm
        out["noise"].append(r)
        print(f"noise {noise_mm:>3} mm | V {r['v']*1e6:7.1f} cm3 err {r['err']*100:+6.1f}% "
              f"| depth {r['depth']*1e3:5.1f} mm | rms {r['plane_rms']*1e3:5.2f} mm "
              f"| cov {r['coverage']*100:3.0f}%")

    print("\n== Q6 geometri lain (noise 1 mm) ==")
    cases = [("sphere_cap", *geom_sphere()),
             ("sphere_cap_tilt10", *geom_sphere(tilt=10.0, seed=7)),
             ("cylinder r50 h40", *geom_cylinder()),
             ("box 100x80x30", *geom_box())]
    for name, pts, v in cases:
        r = run(pts, v)
        r["name"] = name
        out["geometry"].append(r)
        print(f"{name:<20} V {r['v']*1e6:7.1f} / {v*1e6:7.1f} cm3 err {r['err']*100:+6.1f}% "
              f"| L {r['length']*1e3:5.1f} W {r['width']*1e3:5.1f} | cov {r['coverage']*100:3.0f}%")

    print("\n== Q8 interaksi voxel x cell (err volume %) ==")
    pts, v = geom_sphere()
    print(f"{'voxel':>6}" + "".join(f"{c:>9}" for c in ("cell2", "cell5", "cell10")))
    for vox in (0.002, 0.005, 0.010):
        row = []
        for cell in (0.002, 0.005, 0.010):
            r = run(pts, v, voxel=vox, cell=cell)
            row.append(r["err"])
            out["interaction"].append(dict(voxel=vox, cell=cell, err=r["err"]))
        print(f"{vox*1e3:>6.0f}" + "".join(f"{e*100:>8.1f}%" for e in row))

    os.makedirs("data", exist_ok=True)
    with open("data/e1_extended.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("\n-> data/e1_extended.json")
    return out


if __name__ == "__main__":
    main()
