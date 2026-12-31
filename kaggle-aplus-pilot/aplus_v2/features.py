from __future__ import annotations

import math
from pathlib import Path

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
                      vdepth_params: dict,
                      geometry_masks: list[np.ndarray] | None = None,
                      geometry_masks_by_prefix: dict[int, list[np.ndarray]] | None = None,
                      statistics_by_prefix: dict[int, dict] | None = None,
                      prefixes: tuple[int, ...] = (5, 10, 15, 20, 27, 30),
                      edge_width_px: int = 2, include_visual_maps: bool = False) -> list[dict]:
    """Synthetic-testable B02/D6 audit; geometry support can vary by frame prefix."""
    frames = np.asarray(frames)
    labels = np.asarray(labels)
    active_mask = np.asarray(active_mask)
    if frames.ndim != 3 or labels.shape != frames.shape[1:] or active_mask.shape != labels.shape:
        raise ValueError("d6_shape_mismatch")
    if unit not in {"m", "mm"}:
        raise ValueError("d6_unit_invalid")
    if edge_width_px < 1:
        raise ValueError("d6_edge_width_invalid")
    h, w = labels.shape
    yy, xx = np.ogrid[:h, :w]
    expected_active = ((xx >= int(vdepth_params["margin_l"])) &
                       (xx < w - int(vdepth_params["margin_r"])) &
                       (yy >= int(vdepth_params["margin_t"])) &
                       (yy < h - int(vdepth_params["margin_b"])))
    if not np.array_equal(active_mask.astype(bool), expected_active):
        raise ValueError("d6_active_mask_mismatch")
    if geometry_masks is None and geometry_masks_by_prefix is None:
        raise ValueError("d6_geometry_masks_required")
    if geometry_masks is not None and not geometry_masks:
        raise ValueError("d6_geometry_masks_empty")
    for masks in ([geometry_masks] if geometry_masks is not None else []) + list((geometry_masks_by_prefix or {}).values()):
        if any(np.asarray(mask).shape != labels.shape for mask in masks):
            raise ValueError("d6_geometry_shape_mismatch")
    initial = np.asarray(labels, dtype=bool)
    active = np.asarray(active_mask, dtype=bool)
    edge = initial & ~ndimage.binary_erosion(initial, structure=np.ones((3, 3), dtype=bool),
                                              iterations=edge_width_px, border_value=0)
    interior = initial & ~edge
    out = []
    previous_depth = None
    previous_count = None
    for count in prefixes:
        if count > frames.shape[0]:
            continue
        if statistics_by_prefix is None:
            stats = stack_statistics(frames[:count], unit=unit)
        else:
            if int(count) not in statistics_by_prefix:
                raise ValueError(f"d6_statistics_prefix_missing:{count}")
            stats = statistics_by_prefix[int(count)]
        depth = stats["median_mm"]
        valid = np.isfinite(depth) & (depth > 0)
        vdepth_result = build_vdepth(depth, params=vdepth_params)
        if vdepth_result["zmed_m"] is None:
            raise ValueError(f"d6_vdepth_reference_unavailable:{count}")
        vdepth = vdepth_result["mask"]
        if geometry_masks_by_prefix is not None:
            if int(count) not in geometry_masks_by_prefix:
                raise ValueError(f"d6_geometry_prefix_missing:{count}")
            prefix_geometry = geometry_masks_by_prefix[int(count)]
        else:
            prefix_geometry = geometry_masks or []
        if not prefix_geometry:
            raise ValueError(f"d6_geometry_masks_empty:{count}")
        geom = np.logical_and.reduce([np.asarray(m, dtype=bool) for m in prefix_geometry])
        after_active = initial & active
        after_depth = after_active & valid
        after_range = after_depth & vdepth
        veval = vdepth & geom
        positive_eval = initial & veval
        losses = {"outside_active_area": int((initial & ~active).sum()),
                  "invalid_depth": int((after_active & ~valid).sum()),
                  "outside_depth_range": int((after_depth & ~vdepth).sum()),
                  "unsupported_geometry": int((after_range & ~geom).sum())}
        if int(positive_eval.sum()) + sum(losses.values()) != int(initial.sum()):
            raise AssertionError("d6_loss_accounting_mismatch")
        sig = stats["sigma_z_mm"]
        values = sig[np.isfinite(sig) & (sig >= 0)]
        def summarize_sigma(class_mask):
            class_values = sig[class_mask & np.isfinite(sig) & (sig >= 0)]
            return {"n": int(class_values.size),
                    "median": float(np.median(class_values)) if class_values.size else None,
                    "q1": float(np.percentile(class_values, 25)) if class_values.size else None,
                    "q3": float(np.percentile(class_values, 75)) if class_values.size else None}
        class_sigma = {"positive": summarize_sigma(initial), "nonpositive": summarize_sigma(~initial)}
        region_sigma = {"edge": summarize_sigma(edge), "interior": summarize_sigma(interior)}
        common_depth = valid if previous_depth is None else valid & np.isfinite(previous_depth)
        median_stability = {"previous_frames": previous_count,
                            "n_common_valid": int(common_depth.sum()),
                            "median_abs_change_mm": (None if previous_depth is None or not common_depth.any()
                                                     else float(np.median(np.abs(depth[common_depth] - previous_depth[common_depth])))),
                            "p95_abs_change_mm": (None if previous_depth is None or not common_depth.any()
                                                  else float(np.percentile(np.abs(depth[common_depth] - previous_depth[common_depth]), 95)))}
        n_imputable = int(np.count_nonzero(veval & ~np.isfinite(sig)))
        row = {"frames": int(count), "n_positive_initial": int(initial.sum()),
                    "n_positive_veval": int(positive_eval.sum()), "losses": losses,
                    "coverage": float(positive_eval.sum() / initial.sum()) if initial.any() else None,
                    "n_veval": int(veval.sum()), "median_depth_stability_mm": median_stability,
                    "sigma_z_mm": {"n_observed": int(values.size),
                                   "median": float(np.median(values)) if values.size else None,
                                   "q1": float(np.percentile(values, 25)) if values.size else None,
                                   "q3": float(np.percentile(values, 75)) if values.size else None,
                                   "n_imputed_candidate": n_imputable,
                                   "imputed_fraction_veval": n_imputable / int(veval.sum()) if veval.any() else None},
                    "sigma_z_by_class_mm": class_sigma, "sigma_z_by_region_mm": region_sigma}
        if include_visual_maps:
            row["visual_maps"] = {"median_depth_mm": depth.astype(np.float32),
                                  "sigma_z_mm": sig.astype(np.float32),
                                  "active_mask": active.astype(np.uint8),
                                  "depth_valid": valid.astype(np.uint8),
                                  "vdepth_mask": vdepth.astype(np.uint8),
                                  "geometry_mask": geom.astype(np.uint8),
                                  "positive_initial": initial.astype(np.uint8),
                                  "positive_after_active": after_active.astype(np.uint8),
                                  "positive_after_valid_depth": after_depth.astype(np.uint8),
                                  "positive_after_depth_range": after_range.astype(np.uint8),
                                  "veval": veval.astype(np.uint8),
                                  "positive_veval": positive_eval.astype(np.uint8),
                                  "edge_mask": edge.astype(np.uint8), "interior_mask": interior.astype(np.uint8)}
        out.append(row)
        previous_depth, previous_count = depth.copy(), int(count)
    return out


def render_d6_visuals(audit_rows: list[dict], output_dir: str | Path) -> list[str]:
    """Write dependency-free SVG summaries and per-prefix masks from an in-memory D6 audit."""
    rows = list(audit_rows)
    if not rows or any(not isinstance(row.get("visual_maps"), dict) for row in rows):
        raise ValueError("d6_visual_maps_required")
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    output_names = ("d6_loss_and_stability.svg", "d6_sigma_class_region.svg", "d6_prefix_maps.svg")
    if any((output / name).exists() for name in output_names):
        raise FileExistsError("d6_visual_output_exists_refusing_overwrite")
    names = ("median_depth_mm", "sigma_z_mm", "positive_initial", "positive_after_active",
             "positive_after_valid_depth", "positive_after_depth_range", "positive_veval")

    def svg_text(x, y, value, size=12, color="#222"):
        return f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" fill="{color}">{value}</text>'

    # Overview: exclusive annotation losses by prefix and temporal median stability.
    width, height = 980, 520
    body = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
            svg_text(18, 28, "D6: loss accounting and temporal stability", 18),
            svg_text(24, 56, "Exclusive positive-label losses", 14)]
    loss_names = ("outside_active_area", "invalid_depth", "outside_depth_range", "unsupported_geometry")
    colors = ("#4778a8", "#e28e2c", "#55a868", "#c44e52")
    max_loss = max(1, max(sum(int(r["losses"].get(k, 0)) for k in loss_names) for r in rows))
    centers = np.linspace(130, 850, len(rows))
    for x, row in zip(centers, rows):
        y0 = 190
        for key, color in zip(loss_names, colors):
            value = int(row["losses"].get(key, 0))
            bar_h = 100.0 * value / max_loss
            y0 -= bar_h
            body.append(f'<rect x="{x-22:.1f}" y="{y0:.1f}" width="44" height="{bar_h:.1f}" fill="{color}"/>')
        body.append(svg_text(x-18, 210, str(row["frames"]), 11))
    for i, (key, color) in enumerate(zip(loss_names, colors)):
        body.append(f'<rect x="{25+i*220}" y="70" width="12" height="12" fill="{color}"/>')
        body.append(svg_text(42+i*220, 81, key, 10))
    body.append(svg_text(24, 242, "Frame prefix (bars are counts; colors follow legend)", 11, "#555"))
    body.append(svg_text(24, 285, "Absolute change in median depth between consecutive prefixes (mm)", 14))
    changes = [r["median_depth_stability_mm"].get("p95_abs_change_mm") for r in rows]
    med_changes = [r["median_depth_stability_mm"].get("median_abs_change_mm") for r in rows]
    values = [float(v) for v in changes + med_changes if v is not None and np.isfinite(v)]
    max_change = max(values, default=1.0) or 1.0
    for x, row, p95, median in zip(centers, rows, changes, med_changes):
        for value, color, shift in ((median, "#4c72b0", -7), (p95, "#dd8452", 7)):
            if value is None or not np.isfinite(value):
                continue
            bar_h = 115.0 * float(value) / max_change
            body.append(f'<rect x="{x+shift-5:.1f}" y="{470-bar_h:.1f}" width="10" height="{bar_h:.1f}" fill="{color}"/>')
        body.append(svg_text(x-18, 490, str(row["frames"]), 11))
    body.extend([f'<rect x="28" y="310" width="12" height="12" fill="#4c72b0"/>', svg_text(45, 321, "median absolute change", 10),
                 f'<rect x="210" y="310" width="12" height="12" fill="#dd8452"/>', svg_text(227, 321, "p95 absolute change", 10), "</svg>"])
    summary_path = output / "d6_loss_and_stability.svg"
    summary_path.write_text("\n".join(body), encoding="utf-8")

    # Sigma summaries keep q1/median/q3 for class and boundary-region comparisons.
    groups = ("positive", "nonpositive", "edge", "interior")
    region_rows = []
    for row in rows:
        stats = {**row["sigma_z_by_class_mm"], **row["sigma_z_by_region_mm"]}
        region_rows.append((int(row["frames"]), stats))
    vals = [float(stat[statkey]) for _, stats in region_rows for key in groups
            for stat in [stats[key]] for statkey in ("q1", "q3")
            if stat.get(statkey) is not None and np.isfinite(stat[statkey])]
    max_sigma = max(vals, default=1.0) or 1.0
    sig_body = [f'<svg xmlns="http://www.w3.org/2000/svg" width="980" height="420" viewBox="0 0 980 420">',
                svg_text(18, 28, "D6: sigma_z distributions by class and positive-region", 18)]
    sig_colors = ("#4c72b0", "#dd8452", "#55a868", "#c44e52")
    x_centers = np.linspace(120, 850, len(region_rows))
    for i, (frames_n, stats) in enumerate(region_rows):
        x = x_centers[i]
        for j, (group, color) in enumerate(zip(groups, sig_colors)):
            item = stats[group]
            q1, q3, med = (item.get(k) for k in ("q1", "q3", "median"))
            if q1 is None or q3 is None or med is None:
                continue
            px = x + (j - 1.5) * 18
            y1, y3, ym = 360 - 280 * float(q1) / max_sigma, 360 - 280 * float(q3) / max_sigma, 360 - 280 * float(med) / max_sigma
            sig_body.append(f'<line x1="{px:.1f}" y1="{y1:.1f}" x2="{px:.1f}" y2="{y3:.1f}" stroke="{color}" stroke-width="3"/>')
            sig_body.append(f'<circle cx="{px:.1f}" cy="{ym:.1f}" r="4" fill="{color}"/>')
        sig_body.append(svg_text(x-16, 390, str(frames_n), 11))
    for i, (group, color) in enumerate(zip(groups, sig_colors)):
        sig_body.append(f'<line x1="{30+i*225}" y1="55" x2="{45+i*225}" y2="55" stroke="{color}" stroke-width="3"/>')
        sig_body.append(svg_text(51+i*225, 59, group, 10))
    sig_body.extend([svg_text(18, 410, "Whiskers: q1–q3; dot: median σz (mm). X axis: frame prefix.", 11, "#555"), "</svg>"])
    sigma_path = output / "d6_sigma_class_region.svg"
    sigma_path.write_text("\n".join(sig_body), encoding="utf-8")

    # Compact raster-like SVG tiles show depth, sigma and the exclusive loss stages.
    tile_w, tile_h, columns, cell_w, cell_h = 128, 72, 3, 230, 105
    map_items = [(row, name) for row in rows for name in names]
    map_rows = math.ceil(len(map_items) / columns)
    map_body = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{columns*cell_w}" height="{map_rows*cell_h}" viewBox="0 0 {columns*cell_w} {map_rows*cell_h}">',
                svg_text(12, 20, "D6: per-prefix depth, temporal sigma, annotation and Veval maps", 16)]
    depth_values = [np.asarray(r["visual_maps"]["median_depth_mm"]) for r in rows]
    depth_parts = [a[np.isfinite(a)] for a in depth_values if np.isfinite(a).any()]
    finite_depth = np.concatenate(depth_parts) if depth_parts else np.empty(0, dtype=np.float32)
    depth_lo, depth_hi = (np.percentile(finite_depth, [5, 95]) if finite_depth.size else (0.0, 1.0))
    sigma_values = [np.asarray(r["visual_maps"]["sigma_z_mm"]) for r in rows]
    sigma_parts = [a[np.isfinite(a)] for a in sigma_values if np.isfinite(a).any()]
    finite_sigma = np.concatenate(sigma_parts) if sigma_parts else np.empty(0, dtype=np.float32)
    sigma_hi = float(np.percentile(finite_sigma, 95)) if finite_sigma.size else 1.0
    for tile_i, (row, name) in enumerate(map_items):
        col, grid_row = tile_i % columns, tile_i // columns
        x0, y0 = col * cell_w + 8, grid_row * cell_h + 26
        source = np.asarray(row["visual_maps"][name])
        ys = np.linspace(0, source.shape[0] - 1, tile_h).astype(np.int64)
        xs = np.linspace(0, source.shape[1] - 1, tile_w).astype(np.int64)
        sampled = source[np.ix_(ys, xs)]
        if name in {"positive_initial", "positive_after_active", "positive_after_valid_depth", "positive_after_depth_range", "positive_veval"}:
            levels = np.where(sampled.astype(bool), 15, 1).astype(np.int8)
            valid_pixels = np.ones(levels.shape, dtype=bool)
            palette = {1: "#e4e8ed", 15: "#1769aa"}
        else:
            finite = np.isfinite(sampled)
            lower, upper = (depth_lo, depth_hi) if name == "median_depth_mm" else (0.0, sigma_hi)
            levels = np.zeros(sampled.shape, dtype=np.int8)
            if upper <= lower:
                upper = lower + 1.0
            levels[finite] = 1 + np.clip(np.rint((sampled[finite] - lower) / (upper - lower) * 14), 0, 14).astype(np.int8)
            valid_pixels = finite
            palette = {level: f"#{level*17:02x}{level*17:02x}{level*17:02x}" for level in range(1, 16)}
        map_body.append(svg_text(x0, y0-5, f"{row['frames']} frames · {name}", 9))
        for level, color in palette.items():
            parts = []
            for yy in range(tile_h):
                for xx in range(tile_w):
                    if valid_pixels[yy, xx] and int(levels[yy, xx]) == level:
                        parts.append(f"M{x0+xx} {y0+yy}h1v1h-1z")
            if parts:
                map_body.append(f'<path fill="{color}" d="{"".join(parts)}"/>')
        map_body.append(f'<rect x="{x0}" y="{y0}" width="{tile_w}" height="{tile_h}" fill="none" stroke="#777" stroke-width="0.5"/>')
    map_body.append("</svg>")
    maps_path = output / "d6_prefix_maps.svg"
    maps_path.write_text("\n".join(map_body), encoding="utf-8")
    return [summary_path.name, sigma_path.name, maps_path.name]
