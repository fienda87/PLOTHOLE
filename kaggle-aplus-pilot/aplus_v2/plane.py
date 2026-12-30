from __future__ import annotations

import numpy as np


def _basis_from_normal(n):
    n = np.asarray(n, dtype=np.float64)
    n = n / max(np.linalg.norm(n), 1e-12)
    ref = np.array([0.0, 0.0, 1.0])
    if abs(float(np.dot(ref, n))) > 0.9:
        ref = np.array([1.0, 0.0, 0.0])
    e1 = np.cross(n, ref)
    e1 /= max(np.linalg.norm(e1), 1e-12)
    e2 = np.cross(n, e1)
    return n, e1, e2


def depth_to_xyz(depth_m: np.ndarray, K: np.ndarray, *, max_range_m: float = 10.0) -> np.ndarray:
    """Project depth grid (H,W) meters to XYZ using intrinsics K (3x3). Returns (H,W,3), NaN where invalid."""
    d = np.asarray(depth_m, dtype=np.float64)
    K = np.asarray(K, dtype=np.float64)
    fx, fy = K[0, 0], K[1, 1]
    cx, cy = K[0, 2], K[1, 2]
    h, w = d.shape
    yy, xx = np.mgrid[0:h, 0:w]
    z = np.where(np.isfinite(d) & (d > 0) & (d <= max_range_m), d, np.nan)
    X = (xx - cx) * z / fx
    Y = (yy - cy) * z / fy
    return np.stack([X, Y, z], axis=-1)


def _sor_voxel(pts: np.ndarray, *, voxel_m: float, sor_k: int = 20, sor_std_mul: float = 2.0) -> np.ndarray:
    from scipy.spatial import cKDTree

    pts = np.asarray(pts, dtype=np.float64)
    if len(pts) > sor_k + 1:
        tree = cKDTree(pts)
        d, _ = tree.query(pts, k=min(sor_k, len(pts)))
        md = d.mean(axis=1)
        keep = md <= md.mean() + sor_std_mul * md.std()
        if keep.sum() > 100:
            pts = pts[keep]
    if voxel_m and voxel_m > 0:
        keys = np.floor(pts / voxel_m).astype(np.int64)
        _, idx, inv = np.unique(keys, axis=0, return_index=True, return_inverse=True)
        cnt = np.bincount(inv, minlength=len(idx)).astype(np.float64)
        out = np.zeros((len(idx), 3))
        for k in range(3):
            out[:, k] = np.bincount(inv, weights=pts[:, k], minlength=len(idx)) / cnt
        pts = out
    return pts


def _ransac_plane(pts: np.ndarray, thresh_m: float, iters: int, rng: np.random.Generator):
    n = len(pts)
    best = None
    best_cnt = -1
    for _ in range(int(iters)):
        i = rng.choice(n, size=3, replace=False)
        p = pts[i]
        normal = np.cross(p[1] - p[0], p[2] - p[0])
        norm = np.linalg.norm(normal)
        if norm < 1e-12:
            continue
        normal = normal / norm
        d = -float(np.dot(normal, p[0]))
        dist = np.abs(pts @ normal + d)
        cnt = int(np.count_nonzero(dist <= thresh_m))
        if cnt > best_cnt:
            best_cnt = cnt
            best = (normal, d)
    return best, best_cnt


def _lsq_plane(pts: np.ndarray):
    c = pts.mean(axis=0)
    _, s, vt = np.linalg.svd(pts - c, full_matrices=False)
    n = vt[-1]
    n = n / max(np.linalg.norm(n), 1e-12)
    d = -float(np.dot(n, c))
    return n, d


def _orient_to_camera(plane, view_origin=(0.0, 0.0, 0.0)):
    n, d = plane
    v = np.asarray(view_origin, dtype=np.float64)
    if float(np.dot(n, v) + d) < 0:
        n = -n
        d = -d
    return n, d


def center_box_mask(shape: tuple[int, int], box_xyxy: tuple[int, int, int, int] | list[int]) -> np.ndarray:
    h, w = shape
    x0, x1, y0, y1 = [int(v) for v in box_xyxy]
    yy, xx = np.mgrid[0:h, 0:w]
    return (xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1)


def select_plane_candidate_points(grid_xyz: np.ndarray, valid_mask: np.ndarray,
                                  box_xyxy: tuple[int, int, int, int] | list[int]) -> np.ndarray:
    inside = center_box_mask(valid_mask.shape, box_xyxy)
    m = np.asarray(valid_mask, dtype=bool) & ~inside
    return np.asarray(grid_xyz[m], dtype=np.float64)


def global_refit_selection_mask(grid_xyz: np.ndarray, valid_mask: np.ndarray, plane_n,
                                plane_d: float, residual_mm: float = 5.0) -> np.ndarray:
    """Global refit selector: all valid grid points, including B2, within residual band."""
    grid = np.asarray(grid_xyz, dtype=np.float64)
    valid = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(grid), axis=-1)
    n = np.asarray(plane_n, dtype=np.float64)
    return valid & (np.abs(np.einsum("...c,c->...", grid, n) + float(plane_d)) < residual_mm / 1000.0)


def fit_plane_aplus(grid_xyz: np.ndarray, valid_mask: np.ndarray, *,
                    box_xyxy: tuple[int, int, int, int] | list[int] = (400, 880, 210, 510),
                    ransac_iters: int = 2000, inlier_mm: float = 5.0, seed: int = 0,
                    voxel_mm: float = 5.0, sor_k: int = 20, sor_std_mul: float = 2.0,
                    refit_passes: int = 2, refit_residual_mm: float = 5.0,
                    view_origin=(0.0, 0.0, 0.0), min_points: int = 200) -> dict:
    """A+ plane: initial RANSAC on peripheral candidates (outside B2) after SOR+voxel;
    then refit_passes global refits selecting from ALL original valid grid points."""
    grid_xyz = np.asarray(grid_xyz, dtype=np.float64)
    valid = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(grid_xyz), axis=-1)
    cand = select_plane_candidate_points(grid_xyz, valid, box_xyxy)
    info = {"ok": False, "n_candidates_raw": int(len(cand))}
    if len(cand) < min_points:
        info["reason"] = "too_few_peripheral_candidates"
        return info
    pts = _sor_voxel(cand, voxel_m=float(voxel_mm) / 1000.0, sor_k=sor_k, sor_std_mul=sor_std_mul)
    info["n_candidates_processed"] = int(len(pts))
    if len(pts) < min_points:
        info["reason"] = "too_few_after_sor_voxel"
        return info
    rng = np.random.default_rng(seed)
    plane, cnt = _ransac_plane(pts, float(inlier_mm) / 1000.0, ransac_iters, rng)
    if plane is None:
        info["reason"] = "ransac_failed"
        return info
    plane = _orient_to_camera(plane, view_origin)
    info["initial_inlier_ratio"] = float(cnt) / float(len(pts))
    info["initial_inlier_count"] = int(cnt)

    all_pts = grid_xyz[valid]
    yy, xx = np.mgrid[0:valid.shape[0], 0:valid.shape[1]]
    x0, x1, y0, y1 = [int(v) for v in box_xyxy]
    inside = (xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1)
    for i in range(int(refit_passes)):
        n, d = plane
        select_grid = global_refit_selection_mask(grid_xyz, valid, n, d, refit_residual_mm)
        sel = select_grid[valid]
        if int(sel.sum()) < 3:
            info["reason"] = f"refit{i+1}_too_few"
            return info
        info[f"refit{i+1}_points_used"] = int(sel.sum())
        plane = _orient_to_camera(_lsq_plane(all_pts[sel]), view_origin)
        n, d = plane
        dist = all_pts @ n + d
        current_inliers = np.isfinite(dist) & (np.abs(dist) < float(refit_residual_mm) / 1000.0)
        inl = np.zeros(valid.shape, dtype=bool)
        inl[valid] = current_inliers
        inlier_count = int(np.count_nonzero(current_inliers))
        info[f"refit{i+1}_inliers"] = inlier_count
        info[f"refit{i+1}_ratio"] = float(inlier_count / max(len(all_pts), 1))
        info[f"refit{i+1}_rms_mm"] = (float(np.sqrt(np.mean(dist[current_inliers] ** 2)) * 1000.0)
                                         if inlier_count else None)
        # support per side of B2 on valid grid
        info[f"refit{i+1}_support_left"] = int(np.count_nonzero(inl & (xx < x0)))
        info[f"refit{i+1}_support_right"] = int(np.count_nonzero(inl & (xx > x1)))
        info[f"refit{i+1}_support_top"] = int(np.count_nonzero(inl & (yy < y0)))
        info[f"refit{i+1}_support_bottom"] = int(np.count_nonzero(inl & (yy > y1)))

    n, d = plane
    info.update({
        "ok": True,
        "plane_n": [float(v) for v in n],
        "plane_d": float(d),
        "normal_toward_camera": bool(float(np.dot(n, np.asarray(view_origin, dtype=np.float64)) + d) >= 0.0),
        "plane_rms_mm": info.get(f"refit{refit_passes}_rms_mm"),
        "inlier_ratio": info.get(f"refit{refit_passes}_ratio"),
    })
    return info


def hole_height_m(grid_xyz: np.ndarray, plane_n, plane_d) -> np.ndarray:
    """Positive depths into cavity. Requires plane normal oriented toward camera (d>0)."""
    n = np.asarray(plane_n, dtype=np.float64)
    s = np.tensordot(grid_xyz, n, axes=([-1], [0])) + float(plane_d)
    return -s


def fit_plane(points: np.ndarray, *, ransac_iters: int = 2000, inlier_mm: float = 5.0,
              refit_passes: int = 2, refit_residual_mm: float = 5.0, seed: int = 0,
              view_origin=(0.0, 0.0, 0.0)) -> dict:
    """Compatibility wrapper: fit on provided points with global refits among those points."""
    pts = np.asarray(points, dtype=np.float64)
    if len(pts) < 50:
        return {"ok": False, "reason": "too_few_points", "n": int(len(pts))}
    rng = np.random.default_rng(seed)
    plane, _ = _ransac_plane(pts, float(inlier_mm) / 1000.0, ransac_iters, rng)
    if plane is None:
        return {"ok": False, "reason": "ransac_failed", "n": int(len(pts))}
    plane = _orient_to_camera(plane, view_origin)
    info = {"ok": True, "n_candidates": int(len(pts))}
    for i in range(int(refit_passes)):
        n, d = plane
        dist = pts @ n + d
        sel = np.abs(dist) < (float(refit_residual_mm) / 1000.0)
        if int(sel.sum()) < 50:
            info.update({"ok": False, "reason": f"refit{i+1}_too_few"})
            return info
        plane = _orient_to_camera(_lsq_plane(pts[sel]), view_origin)
        n, d = plane
        dist = pts @ n + d
        inl2 = np.abs(dist) < (float(refit_residual_mm) / 1000.0)
        info[f"refit{i+1}_rms_mm"] = float(np.sqrt(np.mean((dist[inl2] ** 2))) * 1000.0) if inl2.any() else None
    n, d = plane
    info.update({"plane_n": [float(v) for v in n], "plane_d": float(d),
                 "plane_rms_mm": info.get(f"refit{refit_passes}_rms_mm"),
                 "inlier_ratio": float(np.mean(np.abs(pts @ n + d) < float(refit_residual_mm) / 1000.0))})
    return info
