from __future__ import annotations

import math

import numpy as np
from scipy import ndimage


def _finite_positive(x: np.ndarray) -> np.ndarray:
    return np.isfinite(x) & (x > 0)


def _depth_to_mm(frame: np.ndarray, unit: str) -> np.ndarray:
    a = np.asarray(frame, dtype=np.float32)
    return a if unit == "mm" else a * np.float32(1000.0)


def stack_statistics(frames: np.ndarray, *, unit: str, row_block: int = 24) -> dict:
    """Streaming median depth and population sigma; only a T×block×W slab is copied."""
    if frames.ndim != 3 or unit not in {"m", "mm"}:
        raise ValueError("depth stack must be (T,H,W) with declared unit m or mm")
    t, h, w = frames.shape
    minimum = max(3, int(math.ceil(t / 2)))
    median_mm = np.full((h, w), np.nan, dtype=np.float32)
    sigma_mm = np.full((h, w), np.nan, dtype=np.float32)
    support = np.zeros((h, w), dtype=np.uint16)
    for y0 in range(0, h, max(1, row_block)):
        y1 = min(h, y0 + max(1, row_block))
        slab = np.asarray(frames[:, y0:y1, :])
        values = _depth_to_mm(slab, unit)
        valid = np.isfinite(values) & (values > 0)
        count = valid.sum(axis=0, dtype=np.uint16)
        masked = np.where(valid, values, np.nan)
        med = np.nanmedian(masked, axis=0).astype(np.float32)
        # float64 accumulation is bounded to one row slab.
        vals64 = np.where(valid, values, 0).astype(np.float64)
        n = np.maximum(count.astype(np.float64), 1)
        mean = vals64.sum(axis=0) / n
        var = np.where(valid, (vals64 - mean[None, :, :]) ** 2, 0).sum(axis=0) / n
        std = np.sqrt(np.maximum(var, 0))
        med[count == 0] = np.nan
        std[count < minimum] = np.nan
        median_mm[y0:y1] = med
        sigma_mm[y0:y1] = std.astype(np.float32)
        support[y0:y1] = count
    return {"median_mm": median_mm, "sigma_z_mm": sigma_mm, "support": support,
            "support_min": minimum, "ddof": 0, "T": t, "units": "mm"}


def drift_metrics_mm(frames: np.ndarray, *, unit: str, roi_xyxy: tuple[int, int, int, int] | list[int]) -> dict:
    if frames.ndim != 3:
        raise ValueError("frames must have shape (T,H,W)")
    x0, x1, y0, y1 = map(int, roi_xyxy)
    t, h, w = frames.shape
    x0, x1 = max(0, x0), min(w - 1, x1)
    y0, y1 = max(0, y0), min(h - 1, y1)
    if x1 < x0 or y1 < y0:
        return {"ok": False, "reason": "roi_empty", "D_mm": None, "end_start_mm": None}
    medians = []
    for i in range(t):
        a = _depth_to_mm(frames[i, y0:y1 + 1, x0:x1 + 1], unit)
        v = a[np.isfinite(a) & (a > 0)]
        medians.append(float(np.median(v)) if v.size else np.nan)
    m = np.asarray(medians, dtype=np.float64)
    valid = m[np.isfinite(m)]
    if not valid.size:
        return {"ok": False, "reason": "roi_has_no_valid_depth", "D_mm": None,
                "end_start_mm": None, "n_valid_frames": 0, "frame_medians_mm": medians}
    first = next((x for x in m if np.isfinite(x)), np.nan)
    last = next((x for x in m[::-1] if np.isfinite(x)), np.nan)
    return {"ok": True, "D_mm": float(np.percentile(valid, 95) - np.percentile(valid, 5)),
            "end_start_mm": float(last - first), "n_valid_frames": int(valid.size), "frame_medians_mm": medians}


def build_vdepth(depth_median: np.ndarray, *, params: dict) -> dict:
    """Pilot Vdepth only; never reads labels or prediction scores."""
    d = np.asarray(depth_median, dtype=np.float32)
    h, w = d.shape
    x0m, x1m, y0m, y1m = [int(x) for x in params["zmed_box_xyxy"]]
    box = d[max(0, y0m):min(h, y1m + 1), max(0, x0m):min(w, x1m + 1)]
    bv = box[np.isfinite(box) & (box > 0)]
    if not bv.size:
        return {"mask": np.zeros(d.shape, dtype=bool), "ok": False, "reason": "pilot_zmed_box_empty",
                "zmed_m": None, "params": params}
    zmed_m = float(np.median(bv) / 1000.0)
    yy, xx = np.ogrid[:h, :w]
    keep = ((xx >= int(params["margin_l"])) & (xx < w - int(params["margin_r"])) &
            (yy >= int(params["margin_t"])) & (yy < h - int(params["margin_b"])))
    depth_m = d / 1000.0
    valid = np.isfinite(depth_m) & (depth_m > float(params["min_depth_m"])) & (depth_m < float(params["max_depth_m"]))
    mask = keep & valid & (depth_m >= zmed_m - float(params["band_near_m"])) & (depth_m <= zmed_m + float(params["band_far_m"]))
    return {"mask": mask, "ok": bool(mask.any()), "reason": None if mask.any() else "vdepth_empty",
            "zmed_m": zmed_m, "params": params}


def _box_average(a: np.ndarray, window: int) -> np.ndarray:
    return ndimage.uniform_filter(np.asarray(a, dtype=np.float64), size=window, mode="constant", cval=0.0)


def compute_local_features(grid_xyz: np.ndarray, valid_mask: np.ndarray, plane_n, plane_d, *,
                           window_px: int, min_valid_points_abs: int = 200, chunk_size: int = 8192) -> dict:
    """Compute geometric features using 2-D moment filters and small batched eigensystems."""
    xyz = np.asarray(grid_xyz, dtype=np.float32)
    valid = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(xyz), axis=-1)
    h_img, w_img = valid.shape
    nwin = int(window_px) ** 2
    count = np.rint(_box_average(valid.astype(np.float64), window_px) * nwin)
    means = [_box_average(np.where(valid, xyz[..., j], 0.0), window_px) * nwin for j in range(3)]
    second = {}
    for j, k in ((0, 0), (0, 1), (0, 2), (1, 1), (1, 2), (2, 2)):
        second[(j, k)] = _box_average(np.where(valid, xyz[..., j] * xyz[..., k], 0.0), window_px) * nwin
    denom = np.maximum(count, 1.0)
    cov = np.empty((h_img, w_img, 6), dtype=np.float32)
    slot = {(0, 0): 0, (0, 1): 1, (0, 2): 2, (1, 1): 3, (1, 2): 4, (2, 2): 5}
    for (j, k), idx in slot.items():
        cov[..., idx] = second[(j, k)] / denom - (means[j] / denom) * (means[k] / denom)
    plane_n = np.asarray(plane_n, dtype=np.float64)
    plane_n /= max(float(np.linalg.norm(plane_n)), 1e-12)
    signed = np.einsum("...c,c->...", xyz, plane_n, optimize=True) + float(plane_d)
    h_mm = -signed * 1000.0
    candidate = valid & (count >= min_valid_points_abs)
    flat = np.flatnonzero(candidate.ravel())
    theta = np.full(valid.shape, np.nan, dtype=np.float32)
    kappa = np.full(valid.shape, np.nan, dtype=np.float32)
    rough = np.full(valid.shape, np.nan, dtype=np.float32)
    cf = cov.reshape(-1, 6)
    tf, kf, rf = theta.ravel(), kappa.ravel(), rough.ravel()
    for start in range(0, flat.size, chunk_size):
        ids = flat[start:start + chunk_size]
        c = cf[ids]
        mats = np.zeros((len(ids), 3, 3), dtype=np.float64)
        mats[:, 0, 0] = c[:, 0]; mats[:, 0, 1] = mats[:, 1, 0] = c[:, 1]
        mats[:, 0, 2] = mats[:, 2, 0] = c[:, 2]
        mats[:, 1, 1] = c[:, 3]; mats[:, 1, 2] = mats[:, 2, 1] = c[:, 4]; mats[:, 2, 2] = c[:, 5]
        eig = np.linalg.eigvalsh(mats)
        eig = np.maximum(eig, 0.0)
        total = eig.sum(axis=1)
        cxx, cxy, cyy = mats[:, 0, 0], mats[:, 0, 1], mats[:, 1, 1]
        cxz, cyz, czz = mats[:, 0, 2], mats[:, 1, 2], mats[:, 2, 2]
        det = cxx * cyy - cxy * cxy
        good = (total > 1e-15) & (det > 1e-15)
        a = np.zeros(len(ids), dtype=np.float64)
        b = np.zeros(len(ids), dtype=np.float64)
        a[good] = (cyy[good] * cxz[good] - cxy[good] * cyz[good]) / det[good]
        b[good] = (cxx[good] * cyz[good] - cxy[good] * cxz[good]) / det[good]
        nlocal = np.column_stack((-a, -b, np.ones(len(ids), dtype=np.float64)))
        nlocal /= np.maximum(np.linalg.norm(nlocal, axis=1, keepdims=True), 1e-15)
        # Local z=f(x,y) regression defines theta; eigenvalues remain for kappa.
        theta_vals = np.degrees(np.arccos(np.clip(np.abs(nlocal @ plane_n), 0.0, 1.0)))
        residual_var = np.full(len(ids), np.nan, dtype=np.float64)
        residual_var[good] = (czz[good] - (cyy[good] * cxz[good] ** 2 - 2 * cxy[good] * cxz[good] * cyz[good] + cxx[good] * cyz[good] ** 2) / det[good])
        residual_var = np.maximum(residual_var, 0.0)
        tf[ids[good]] = theta_vals[good]
        kf[ids[good]] = eig[good, 0] / total[good]
        rf[ids[good]] = np.sqrt(residual_var[good]) * 1000.0
    geom_valid = candidate & np.isfinite(theta) & np.isfinite(kappa) & np.isfinite(rough) & np.isfinite(h_mm)
    return {"h_mm": np.where(geom_valid, h_mm, np.nan).astype(np.float32),
            "theta_deg": np.where(geom_valid, theta, np.nan), "kappa": np.where(geom_valid, kappa, np.nan),
            "R_mm": np.where(geom_valid, rough, np.nan), "geom_valid": geom_valid,
            "local_count": count.astype(np.float32), "window_px": int(window_px), "min_valid_points_abs": int(min_valid_points_abs)}


def build_veval(vdepth: np.ndarray, geometry_masks: list[np.ndarray]) -> np.ndarray:
    if not geometry_masks:
        raise ValueError("at least one candidate geometry mask is required")
    v = np.asarray(vdepth, dtype=bool).copy()
    for m in geometry_masks:
        if np.shape(m) != v.shape:
            raise ValueError("geometry mask shape mismatch")
        v &= np.asarray(m, dtype=bool)
    return v


def coverage_report(gt: np.ndarray, vdepth: np.ndarray, veval: np.ndarray) -> dict:
    y = np.asarray(gt, dtype=bool)
    denom = int(y.sum())
    return {"gt_positive": denom, "vdepth_positive": int(np.count_nonzero(y & vdepth)),
            "veval_positive": int(np.count_nonzero(y & veval)),
            "coverage_vdepth": float(np.count_nonzero(y & vdepth) / denom) if denom else None,
            "coverage_veval": float(np.count_nonzero(y & veval) / denom) if denom else None}


def audit_d6_prefixes(frames: np.ndarray, labels: np.ndarray, *, unit: str, active_mask: np.ndarray,
                      depth_min_m: float, depth_max_m: float, geometry_masks: list[np.ndarray],
                      prefixes: tuple[int, ...] = (5, 10, 15, 20, 27, 30)) -> list[dict]:
    """Synthetic-testable B02/D6 audit. Caller supplies registered masks and pending limits."""
    if frames.ndim != 3 or labels.shape != frames.shape[1:] or active_mask.shape != labels.shape:
        raise ValueError("d6_shape_mismatch")
    if unit not in {"m", "mm"} or not (0 < depth_min_m < depth_max_m):
        raise ValueError("d6_unit_or_depth_range_invalid")
    if any(mask.shape != labels.shape for mask in geometry_masks):
        raise ValueError("d6_geometry_shape_mismatch")
    initial = np.asarray(labels, dtype=bool)
    active = np.asarray(active_mask, dtype=bool)
    geom = np.logical_and.reduce([np.asarray(m, dtype=bool) for m in geometry_masks]) if geometry_masks else np.ones_like(active)
    out = []
    for count in prefixes:
        if count > frames.shape[0]:
            continue
        stats = stack_statistics(frames[:count], unit=unit)
        depth = stats["median_mm"]
        valid = np.isfinite(depth) & (depth > 0)
        in_range = valid & (depth > depth_min_m * 1000) & (depth < depth_max_m * 1000)
        after_active = initial & active
        after_depth = after_active & valid
        after_range = after_depth & in_range
        veval = active & in_range & geom
        positive_eval = initial & veval
        losses = {"outside_active_area": int((initial & ~active).sum()),
                  "invalid_depth": int((after_active & ~valid).sum()),
                  "outside_depth_range": int((after_depth & ~in_range).sum()),
                  "unsupported_geometry": int((after_range & ~geom).sum())}
        if int(positive_eval.sum()) + sum(losses.values()) != int(initial.sum()):
            raise AssertionError("d6_loss_accounting_mismatch")
        sig = stats["sigma_z_mm"]
        values = sig[np.isfinite(sig) & (sig >= 0)]
        class_sigma = {}
        for name, class_mask in (("positive", initial), ("nonpositive", ~initial)):
            class_values = sig[class_mask & np.isfinite(sig) & (sig >= 0)]
            class_sigma[name] = {"n": int(class_values.size),
                                 "median": float(np.median(class_values)) if class_values.size else None,
                                 "q1": float(np.percentile(class_values, 25)) if class_values.size else None,
                                 "q3": float(np.percentile(class_values, 75)) if class_values.size else None}
        n_imputable = int(np.count_nonzero(veval & ~np.isfinite(sig)))
        out.append({"frames": int(count), "n_positive_initial": int(initial.sum()),
                    "n_positive_veval": int(positive_eval.sum()), "losses": losses,
                    "coverage": float(positive_eval.sum() / initial.sum()) if initial.any() else None,
                    "sigma_z_mm": {"n_observed": int(values.size),
                                   "median": float(np.median(values)) if values.size else None,
                                   "q1": float(np.percentile(values, 25)) if values.size else None,
                                   "q3": float(np.percentile(values, 75)) if values.size else None,
                                   "n_imputed_candidate": n_imputable,
                                   "imputed_fraction_veval": n_imputable / int(veval.sum()) if veval.any() else None},
                    "sigma_z_by_class_mm": class_sigma})
    return out
