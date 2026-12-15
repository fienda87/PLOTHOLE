"""Visualisasi per-tahap pipeline pothole.py untuk satu folder capture.

Jalankan: python viz_pipeline.py "data/datar_0p50m_191159"
Output: <folder>/viz/*.png + viz/summary.json
"""
from __future__ import annotations
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from pothole import (pointcloud_from_depth, preprocess, fit_reference_plane,
                     raster_depth, hole_roi, obb_2d, DEFAULTS)

def save(fig, path):
    fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)

def main(folder):
    os.makedirs(os.path.join(folder, "viz"), exist_ok=True)
    med = np.load(os.path.join(folder, "depth_median.npy"))  # meter
    std = np.load(os.path.join(folder, "depth_std.npy"))    # mm
    K = np.load(os.path.join(folder, "K.npy"))
    fx, fy, cx, cy = float(K[0,0]), float(K[1,1]), float(K[0,2]), float(K[1,2])
    meta = json.load(open(os.path.join(folder, "meta.json"), encoding="utf-8"))

    # 0) Median + std antar-frame
    fig, ax = plt.subplots(1, 2, figsize=(10,4))
    im0=ax[0].imshow(med*1000, cmap='turbo'); ax[0].set_title('Depth median (mm)'); ax[0].axis('off')
    fig.colorbar(im0, ax=ax[0], fraction=0.046)
    im1=ax[1].imshow(std, cmap='magma'); ax[1].set_title('Std antar-frame (mm)'); ax[1].axis('off')
    fig.colorbar(im1, ax=ax[1], fraction=0.046)
    save(fig, os.path.join(folder,'viz','0_median_std.png'))

    # 1) RGB + depth
    fig, ax = plt.subplots(1, 2, figsize=(10, 4))
    rgb_path = os.path.join(folder, "rgb.png")
    if os.path.exists(rgb_path):
        ax[0].imshow(plt.imread(rgb_path)); ax[0].set_title("RGB")
    else:
        ax[0].text(0.5,0.5,"rgb.png tidak ada",ha='center'); ax[0].set_title("RGB")
    ax[0].axis('off')
    d = med.copy(); d[~np.isfinite(d)] = np.nan
    im = ax[1].imshow(d*1000, cmap='turbo'); ax[1].set_title('Depth median (mm)')
    ax[1].axis('off'); fig.colorbar(im, ax=ax[1], fraction=0.046)
    save(fig, os.path.join(folder, "viz", "1_rgb_depth.png"))

    # 2) raw point cloud (top-down Z)
    pts = pointcloud_from_depth(med, fx, fy, cx, cy)
    fig, ax = plt.subplots(figsize=(6,5))
    s = pts
    if len(s) > 120000:
        s = s[np.random.default_rng(0).choice(len(s), 120000, replace=False)]
    sc = ax.scatter(s[:,0]*1000, s[:,1]*1000, c=s[:,2]*1000, s=0.2, cmap='turbo')
    ax.set_aspect('equal'); ax.set_xlabel('X (mm)'); ax.set_ylabel('Y (mm)')
    ax.set_title(f'2) Point cloud mentah (N={len(pts)})')
    fig.colorbar(sc, ax=ax, label='Z (mm)')
    save(fig, os.path.join(folder, "viz", "2_pointcloud_raw.png"))

    # 3) preprocess
    p = dict(DEFAULTS)
    pts_p = preprocess(pts.copy(), p['voxel'], p['sor_k'], p['sor_std'])
    fig, ax = plt.subplots(figsize=(6,5))
    s = pts_p
    if len(s) > 120000:
        s = s[np.random.default_rng(0).choice(len(s), 120000, replace=False)]
    sc = ax.scatter(s[:,0]*1000, s[:,1]*1000, c=s[:,2]*1000, s=0.3, cmap='turbo')
    ax.set_aspect('equal'); ax.set_xlabel('X (mm)'); ax.set_ylabel('Y (mm)')
    ax.set_title(f'3) Setelah voxel+SOR (N={len(pts_p)})')
    fig.colorbar(sc, ax=ax, label='Z (mm)')
    save(fig, os.path.join(folder, "viz", "3_preprocess.png"))

    # 4) RANSAC plane
    plane, inl, diag = fit_reference_plane(pts_p, p['ransac_thresh'], p['t_hole'], p['ring_max_factor'], view_origin=(0,0,0))
    fig, ax = plt.subplots(figsize=(6,5))
    s = pts_p
    if len(s) > 120000:
        idx = np.random.default_rng(0).choice(len(s), 120000, replace=False)
        s = s[idx]; inl_s = inl[idx]
    else:
        inl_s = inl
    ax.scatter(s[~inl_s,0]*1000, s[~inl_s,1]*1000, c='lightgray', s=0.2, label='outlier')
    ax.scatter(s[inl_s,0]*1000, s[inl_s,1]*1000, c='tab:blue', s=0.2, label='inlier bidang')
    ax.set_aspect('equal'); ax.set_xlabel('X (mm)'); ax.set_ylabel('Y (mm)')
    ax.legend(markerscale=10)
    ax.set_title(f'4) RANSAC bidang (inlier={inl.sum()}, rms={diag.get("rms",np.nan)*1000:.2f} mm)')
    save(fig, os.path.join(folder, "viz", "4_ransac_plane.png"))

    # 5) height field
    field, occ, centers, _, _ = raster_depth(pts_p, plane, p['cell'])
    hmap = field.copy(); hmap[~occ] = np.nan
    X = centers[...,0]*1000; Y = centers[...,1]*1000
    extent=[X.min(), X.max(), Y.min(), Y.max()]
    fig, ax = plt.subplots(figsize=(6,5))
    im = ax.imshow(hmap*1000, origin='lower', cmap='coolwarm', extent=extent)
    ax.set_aspect('equal'); ax.set_xlabel('X (mm)'); ax.set_ylabel('Y (mm)')
    ax.set_title('5) Peta tinggi relatif bidang (mm)')
    fig.colorbar(im, ax=ax, label='tinggi (mm), + = di bawah bidang')
    save(fig, os.path.join(folder, "viz", "5_height_map.png"))

    # 6) ROI lubang
    roi = hole_roi(field, p['t_hole'])
    fig, ax = plt.subplots(figsize=(6,5))
    ax.imshow(hmap*1000, origin='lower', cmap='coolwarm', extent=extent)
    if roi.any():
        ax.contour(X, Y, roi.astype(float), levels=[0.5], colors='lime')
    nroi=int(roi.sum())
    title=f'6) ROI lubang (t_hole={p["t_hole"]*1000:.0f} mm), sel={nroi}'
    if nroi >= 5:
        L,W,ang = obb_2d(centers[roi])
        ax.set_title(title + f' | OBB {L*1000:.1f}x{W*1000:.1f} mm')
    else:
        ax.set_title(title + ' | tidak ada lubang terdeteksi')
    ax.set_aspect('equal'); ax.set_xlabel('X (mm)'); ax.set_ylabel('Y (mm)')
    save(fig, os.path.join(folder, "viz", "6_roi.png"))

    # 7) Cross-section lewat tengah peta
    mid = hmap.shape[0]//2
    row = hmap[mid, :]*1000
    xs = X[mid, :]
    fig, ax = plt.subplots(figsize=(8,3))
    ax.plot(xs, row, lw=1)
    ax.axhline(0, color='k', lw=0.8, ls='--', label='bidang referensi')
    ax.axhline(p['t_hole']*1000, color='r', lw=0.8, ls='--', label='t_hole')
    ax.set_xlabel('X (mm)'); ax.set_ylabel('tinggi relatif (mm)')
    ax.set_title('7) Profil melintang (baris tengah peta tinggi)')
    ax.legend(); ax.grid(True, alpha=0.3)
    save(fig, os.path.join(folder,'viz','7_cross_section.png'))

    summary = {
        'folder': folder, 'meta_distance_m': meta.get('distance_m'),
        'median_mm': meta.get('depth_median_mm'), 'valid_ratio': meta.get('valid_ratio'),
        'n_raw': int(len(pts)), 'n_preprocess': int(len(pts_p)),
        'plane_inliers': int(inl.sum()), 'plane_rms_mm': float(diag.get('rms', np.nan))*1000,
        'roi_cells': int(roi.sum()), 't_hole_mm': p['t_hole']*1000, 'cell_mm': p['cell']*1000,
        'max_height_mm': float(np.nanmax(hmap)*1000) if np.isfinite(np.nanmax(hmap)) else None,
    }
    # 8) 3D point cloud (tinggi relatif)
    try:
        from mpl_toolkits.mplot3d import Axes3D  # noqa
        s = pts_p
        if len(s) > 60000:
            s = s[np.random.default_rng(0).choice(len(s), 60000, replace=False)]
        # tinggi relatif terhadap bidang utk warna
        n = np.asarray(plane[0], float); n = n/np.linalg.norm(n)
        d = float(plane[1])
        h = (s @ n + d)
        fig = plt.figure(figsize=(7,5)); ax = fig.add_subplot(111, projection='3d')
        sc=ax.scatter(s[:,0]*1000, s[:,1]*1000, s[:,2]*1000, c=h*1000, cmap='coolwarm', s=0.3)
        ax.set_xlabel('X (mm)'); ax.set_ylabel('Y (mm)'); ax.set_zlabel('Z (mm)')
        ax.set_title('8) Point cloud 3D (warna=tinggi relatif bidang)')
        fig.colorbar(sc, ax=ax, shrink=0.6, label='mm')
        save(fig, os.path.join(folder,'viz','8_3d_height.png'))
    except Exception as e:
        print('skip 3d:', e)

    # 9) Ringkasan angka

    fig, ax = plt.subplots(figsize=(7,3)); ax.axis('off')
    lines = [
        f"Folder: {folder}",
        f"median depth: {summary['median_mm']:.1f} mm | valid_ratio: {summary['valid_ratio']:.3f}",
        f"Point cloud: {summary['n_raw']} -> preprocess: {summary['n_preprocess']}",
        f"RANSAC inlier: {summary['plane_inliers']} | RMS bidang: {summary['plane_rms_mm']:.2f} mm",
        f"ROI sel (t_hole={summary['t_hole_mm']:.0f} mm, cell={summary['cell_mm']:.0f} mm): {summary['roi_cells']}",
        f"max height: {summary['max_height_mm']:.1f} mm" if summary['max_height_mm'] else "max height: n/a",
        "Catatan: ROI besar = scene bukan lubang (pilot datar/objek).",
    ]
    ax.text(0.01,0.98, "\n".join(lines), va='top', family='monospace', fontsize=10)
    ax.set_title('9) Ringkasan tahap pipeline')
    save(fig, os.path.join(folder,'viz','9_ringkasan.png'))

    json.dump(summary, open(os.path.join(folder,'viz','summary.json'),'w',encoding='utf-8'), indent=2, ensure_ascii=False)
    print(json.dumps(summary, indent=2, ensure_ascii=False))

if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'data/datar_0p50m_191159')
