from __future__ import annotations

import csv
import hashlib
import itertools
import json
import math
import os
import platform
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "kaggle-aplus-pilot"))

from aplus_v2.features import (  # noqa: E402
    audit_d6_prefixes,
    build_vdepth,
    compute_local_features,
    drift_metrics_mm,
    stack_statistics,
)
import aplus_v2.features as features_impl  # noqa: E402
import aplus_v2.plane as plane_impl  # noqa: E402
from aplus_v2.plane import depth_to_xyz, fit_plane_aplus  # noqa: E402
from aplus_v2.qc import c14_plane_status  # noqa: E402


PILOT_IDS = ("L01", "L02", "L03", "L04", "L06", "L08", "L09", "L10", "L12", "L13", "L14")
PREFIXES = (5, 10, 15, 20, 27, 30)
WINDOWS = (21, 31, 41)
B2 = (400, 880, 210, 510)
DRIFT_ROI = (320, 959, 180, 539)  # inclusive form of the established central-half ROI
CENTRE_ROI = (320, 959, 180, 539)
OUTER_EDGE_PX = 72  # 10% of the 720 px image height, fixed for descriptive summaries
TARGET_INFO = {
    "datar_0p50m_143859": ("irregular_pavement_edge", "peripheral_only", "medium", "Broken pavement edge and operator visible; no clean reference plane."),
    "datar_0p50m_165908": ("pothole_or_excavation_scene", "peripheral_only", "high", "Visible cavity; surrounding pavement only is diagnostically plane-like."),
    "datar_0p50m_171020": ("pothole_or_excavation_scene", "peripheral_only", "high", "Visible cavity; historical status remains invalid."),
    "datar_0p70m_023304": ("uniform_low_texture_surface_unknown", "not_eligible", "low", "Uniform pale surface; material and physical plane target are unknown."),
    "datar_0p70m_023602": ("black_grid_fabric", "not_eligible", "high", "Folded dark grid fabric; not a rigid plane target."),
    "datar_0p70m_024009": ("black_grid_fabric", "not_eligible", "high", "Folded dark grid fabric; not a rigid plane target."),
    "datar_0p70m_024754": ("rough_pavement_surface", "surface_diagnostic", "medium", "Paved surface with a repair-like region; no independent plane truth."),
    "datar_0p70m_141057": ("rough_pavement_surface", "surface_diagnostic", "high", "Textured pavement with tripod visible; not an independently surveyed plane."),
    "datar_0p70m_141712": ("rough_pavement_surface", "surface_diagnostic", "high", "Textured pavement with tripod visible; not an independently surveyed plane."),
    "datar_0p70m_141731": ("patchy_pavement_surface", "surface_diagnostic", "medium", "Patchy pavement; target flatness is not independently confirmed."),
    "datar_0p70m_142036": ("pavement_with_saved_label", "surface_diagnostic", "medium", "Pavement image and a saved GT mask are present; label is not used for E2 statistics."),
    "datar_0p70m_143636": ("rough_pavement_surface", "surface_diagnostic", "high", "Pavement and operator/tripod are visible; not an independent plane reference."),
    "datar_0p70m_143709": ("rough_pavement_surface", "surface_diagnostic", "medium", "Pavement with a broad patch; physical flatness is unknown."),
    "datar_0p70m_143732": ("rough_pavement_surface", "surface_diagnostic", "medium", "Pavement with a broad patch; physical flatness is unknown."),
    "datar_0p70m_143940": ("pothole_or_excavation_scene", "peripheral_only", "high", "Visible cavity; use peripheral plane only as a diagnostic."),
    "datar_0p70m_165557": ("pothole_or_excavation_scene", "peripheral_only", "high", "Visible cavity; historical status is pilot-e2."),
    "datar_0p70m_170856": ("pothole_or_excavation_scene", "peripheral_only", "high", "Visible cavity; historical status remains invalid."),
    "datar_0p90m_143750": ("rough_pavement_surface", "surface_diagnostic", "medium", "Rough paved surface with operator/tripod; no surveyed plane truth."),
    "datar_0p90m_143803": ("slab_with_round_opening", "peripheral_only", "high", "Concrete slabs and a round opening are visible; not a flat calibration target."),
    "datar_0p90m_143832": ("pothole_or_excavation_scene", "peripheral_only", "high", "Visible cavity; use peripheral plane only as a diagnostic."),
    "datar_0p90m_165944": ("pothole_or_excavation_scene", "peripheral_only", "high", "Visible cavity; historical status is pilot-e2."),
    "datar_0p90m_171056": ("pothole_or_excavation_scene", "peripheral_only", "high", "Visible cavity; historical status remains invalid."),
}
VDEPTH = {
    "margin_l": 250,
    "margin_r": 200,
    "margin_t": 0,
    "margin_b": 0,
    "band_near_m": 0.20,
    "band_far_m": 0.15,
    "zmed_box_xyxy": [250, 1079, 120, 600],
    "min_depth_m": 0.05,
    "max_depth_m": 3.0,
}


def json_cell(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256(path: Path) -> str | None:
    if not path.is_file():
        return None
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_csv(path: Path, rows: list[dict], fields: list[str] | None = None):
    if fields is None:
        fields = list(dict.fromkeys(key for row in rows for key in row))
    temp = path.with_name(path.name + ".tmp")
    with temp.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: json_cell(value) if isinstance(value, (dict, list, tuple)) else value
                             for key, value in row.items()})
    temp.replace(path)


def read_csv_rows(path: Path) -> list[dict]:
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    for row in rows:
        for key, value in row.items():
            if value == "":
                row[key] = None
                continue
            try:
                row[key] = int(value)
                continue
            except (TypeError, ValueError):
                pass
            try:
                row[key] = float(value)
            except (TypeError, ValueError):
                pass
    return rows


def write_json(path: Path, payload: dict):
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
    temp.replace(path)


def log(message: str):
    line = f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}"
    print(line, flush=True)
    with (OUT / "progress.log").open("a", encoding="utf-8") as stream:
        stream.write(line + "\n")


def qstats(values: np.ndarray) -> dict:
    x = np.asarray(values, dtype=np.float64)
    x = x[np.isfinite(x)]
    if not x.size:
        return {"n": 0, "q1": None, "median": None, "q3": None, "iqr": None, "p95": None}
    q1, med, q3, p95 = np.percentile(x, [25, 50, 75, 95])
    return {"n": int(x.size), "q1": float(q1), "median": float(med), "q3": float(q3),
            "iqr": float(q3 - q1), "p95": float(p95)}


def active_mask(shape: tuple[int, int]) -> np.ndarray:
    h, w = shape
    yy, xx = np.ogrid[:h, :w]
    return ((xx >= VDEPTH["margin_l"]) & (xx < w - VDEPTH["margin_r"]) &
            (yy >= VDEPTH["margin_t"]) & (yy < h - VDEPTH["margin_b"]))


def rgb_shape(path: Path):
    if not path.exists():
        return None, None
    with Image.open(path) as image:
        return image.size, image.mode


def read_source_rows() -> tuple[list[dict], dict[str, dict]]:
    manifest_path = ROOT / "kaggle-aplus-pilot/aplus_v2/templates/manifest_template.csv"
    with manifest_path.open("r", newline="", encoding="utf-8-sig") as stream:
        manifest = {row["session_id"]: row for row in csv.DictReader(stream)}
    rows: list[dict] = []
    by_id: dict[str, dict] = {}
    for sid in PILOT_IDS:
        mrow = manifest[sid]
        folder = ROOT / "data" / Path(mrow["path_rel"])
        row = inspect_source(folder, sid, "pilot", mrow.get("status", ""), "", "")
        row["unit_declared"] = mrow.get("depth_unit", "")
        row["physical_hole_id"] = mrow.get("physical_hole_id", "")
        row["identity_verified"] = mrow.get("identity_verified", "")
        row["analysis_target_type"] = "road_hole_pilot"
        row["analysis_temporal_eligible"] = row["input_status"] == "readable"
        row["analysis_plane_scope"] = "pilot_reference_plane_and_geometry"
        rows.append(row)
        by_id[sid] = {"folder": folder, "row": row}
    for folder in sorted((ROOT / "data").glob("datar_*")):
        meta = read_json(folder / "meta.json") if (folder / "meta.json").is_file() else {}
        target_type, plane_scope, confidence, note = TARGET_INFO.get(
            folder.name, ("unknown", "not_eligible", "low", "No visual classification recorded."))
        row = inspect_source(folder, folder.name, "e2", meta.get("status", "NOT_RECORDED"),
                             meta.get("status_reason", ""), note)
        row["unit_declared"] = "mm from capture.py raw depth_frames.npy contract"
        row["analysis_target_type"] = target_type
        row["target_visual_confidence"] = confidence
        row["analysis_temporal_eligible"] = row["input_status"] == "readable"
        row["analysis_plane_scope"] = plane_scope
        row["analysis_plane_eligible"] = plane_scope in {"surface_diagnostic", "peripheral_only"} and row["K_valid"]
        row["status_historical"] = meta.get("status", "NOT_RECORDED")
        rows.append(row)
        by_id[folder.name] = {"folder": folder, "row": row}
    seen_depth_hashes = {}
    for row in rows:
        digest = row.get("sha256_depth_frames")
        row["duplicate_depth_stack_of"] = seen_depth_hashes.get(digest, "") if digest else ""
        if digest:
            seen_depth_hashes.setdefault(digest, row["source_id"])
    return rows, by_id


def inspect_source(folder: Path, source_id: str, kind: str, status: str, reason: str, visual_note: str) -> dict:
    result = {
        "source_id": source_id,
        "source_kind": kind,
        "path_rel": str(folder.relative_to(ROOT)).replace("\\", "/"),
        "historical_status": status or "NOT_RECORDED",
        "historical_status_reason": reason,
        "visual_note": visual_note,
        "target_visual_confidence": "",
        "unit_declared": "",
        "T_actual": None,
        "fps": None,
        "width": None,
        "height": None,
        "depth_dtype": "",
        "K": "",
        "K_valid": False,
        "meta_distance_nominal_m": None,
        "meta_depth_median_mm": None,
        "meta_valid_ratio": None,
        "meta_socket": "",
        "meta_intrinsics_delta_max": None,
        "rgb_depth_registration_metadata": "not_explicitly_documented",
        "stereo_config": "",
        "rgb_available": False,
        "rgb_size": None,
        "rgb_mode": None,
        "labels_available": False,
        "label_shape": None,
        "label_values_valid": None,
        "label_json": False,
        "stored_median_available": False,
        "stored_sigma_available": False,
        "input_status": "missing",
    }
    for name, col in (("depth_frames.npy", "sha256_depth_frames"), ("K.npy", "sha256_K"),
                      ("labels_gt.npy", "sha256_labels"), ("meta.json", "sha256_meta"),
                      ("config.json", "sha256_config"), ("rgb.png", "sha256_rgb"),
                      ("depth_median.npy", "sha256_stored_median"), ("depth_std.npy", "sha256_stored_sigma"),
                      ("labels_gt.json", "sha256_label_json")):
        result[col] = sha256(folder / name)
    result["rgb_available"] = (folder / "rgb.png").is_file()
    result["labels_available"] = (folder / "labels_gt.npy").is_file()
    result["label_json"] = (folder / "labels_gt.json").is_file()
    result["stored_median_available"] = (folder / "depth_median.npy").is_file()
    result["stored_sigma_available"] = (folder / "depth_std.npy").is_file()
    size, mode = rgb_shape(folder / "rgb.png")
    result["rgb_size"], result["rgb_mode"] = size, mode
    try:
        meta = read_json(folder / "meta.json")
        config = read_json(folder / "config.json")
        frames = np.load(folder / "depth_frames.npy", mmap_mode="r", allow_pickle=False)
        K = np.load(folder / "K.npy", allow_pickle=False)
        result.update({"T_actual": int(frames.shape[0]), "height": int(frames.shape[1]),
                       "width": int(frames.shape[2]), "depth_dtype": str(frames.dtype),
                       "fps": meta.get("fps"), "meta_distance_nominal_m": meta.get("distance_m"),
                       "meta_depth_median_mm": meta.get("depth_median_mm"),
                       "meta_valid_ratio": meta.get("valid_ratio"),
                       "meta_socket": meta.get("socket", ""),
                       "K": K.tolist(), "K_valid": bool(K.shape == (3, 3) and np.all(np.isfinite(K)) and
                                                          K[0, 0] > 0 and K[1, 1] > 0),
                       "stereo_config": {k: config.get(k) for k in
                                         ("stereo_size", "rgb_size", "subpixel", "lr_check",
                                          "extended_disparity", "median_filter", "spatial_filter",
                                          "temporal_filter", "speckle_filter")}})
        if K.shape == (3, 3) and all(key in meta for key in ("fx", "fy", "cx", "cy")):
            meta_K = np.array([[meta["fx"], 0, meta["cx"]], [0, meta["fy"], meta["cy"]], [0, 0, 1]], dtype=float)
            result["meta_intrinsics_delta_max"] = float(np.max(np.abs(K - meta_K)))
        registration = {key: meta[key] for key in meta
                        if any(token in key.lower() for token in ("align", "register", "extrinsic", "transform"))}
        result["rgb_depth_registration_metadata"] = json_cell(registration) if registration else "not_explicitly_documented"
        if result["labels_available"]:
            labels = np.load(folder / "labels_gt.npy", mmap_mode="r", allow_pickle=False)
            result["label_shape"] = list(labels.shape)
            result["label_values_valid"] = bool(labels.shape == frames.shape[1:] and
                                                 np.all(np.isin(np.unique(labels), [0, 1])))
        result["input_status"] = "readable" if frames.ndim == 3 and K.shape == (3, 3) else "shape_or_K_invalid"
    except Exception as exc:
        result["input_status"] = f"unreadable:{type(exc).__name__}:{exc}"
    return result


def pair_stats(a: dict, b: dict) -> dict:
    ma, mb = a["median_mm"], b["median_mm"]
    sa, sb = a["sigma_z_mm"], b["sigma_z_mm"]
    ca, cb = a["support"], b["support"]
    common_depth = np.isfinite(ma) & np.isfinite(mb)
    common_sigma = np.isfinite(sa) & np.isfinite(sb)
    d = np.abs(mb[common_depth] - ma[common_depth])
    ds = np.abs(sb[common_sigma] - sa[common_sigma])
    return {
        "n_common_depth": int(common_depth.sum()),
        "median_abs_delta_depth_mm": float(np.median(d)) if d.size else None,
        "p95_abs_delta_depth_mm": float(np.percentile(d, 95)) if d.size else None,
        "n_common_sigma": int(common_sigma.sum()),
        "median_abs_delta_sigma_mm": float(np.median(ds)) if ds.size else None,
        "p95_abs_delta_sigma_mm": float(np.percentile(ds, 95)) if ds.size else None,
        "median_signed_delta_sigma_mm": float(np.median(sb[common_sigma] - sa[common_sigma])) if ds.size else None,
        "support_valid_pixels_a": int(np.count_nonzero(ca > 0)),
        "support_valid_pixels_b": int(np.count_nonzero(cb > 0)),
        "support_sigma_pixels_a": int(np.isfinite(sa).sum()),
        "support_sigma_pixels_b": int(np.isfinite(sb).sum()),
        "common_depth_fraction_of_grid": float(common_depth.mean()),
        "common_sigma_fraction_of_grid": float(common_sigma.mean()),
    }


def stage_loss(labels: np.ndarray, active: np.ndarray, valid: np.ndarray,
               vdepth: np.ndarray, geom: np.ndarray) -> dict:
    initial = np.asarray(labels, dtype=bool)
    after_active = initial & active
    after_valid = after_active & valid
    after_range = after_valid & vdepth
    veval = after_range & geom
    losses = {
        "loss_outside_active": int((initial & ~active).sum()),
        "loss_invalid_depth": int((after_active & ~valid).sum()),
        "loss_outside_range": int((after_valid & ~vdepth).sum()),
        "loss_unsupported_geometry": int((after_range & ~geom).sum()),
    }
    if int(veval.sum()) + sum(losses.values()) != int(initial.sum()):
        raise AssertionError("GTinitial != GT_Veval + four exclusive losses")
    return {"gt_initial": int(initial.sum()), "gt_after_active": int(after_active.sum()),
            "gt_after_valid_depth": int(after_valid.sum()), "gt_after_range": int(after_range.sum()),
            "gt_veval": int(veval.sum()), "coverage": float(veval.sum() / initial.sum()) if initial.any() else None,
            "n_veval": int(veval.sum()), **losses, "invariant_ok": True}


def fit_plane_aplus_thresholds(grid_xyz: np.ndarray, valid_mask: np.ndarray, *,
                               inlier_thresholds_mm: tuple[int, ...], voxel_mm: int,
                               box_xyxy: tuple[int, int, int, int] = B2,
                               preprocessed_points: np.ndarray | None = None,
                               n_candidates_raw: int | None = None) -> dict[int, dict]:
    """Cache deterministic SOR/voxel points and compare all thresholds in one RANSAC pass."""
    grid = np.asarray(grid_xyz, dtype=np.float64)
    valid = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(grid), axis=-1)
    if preprocessed_points is None:
        candidates = plane_impl.select_plane_candidate_points(grid, valid, box_xyxy)
        points = plane_impl._sor_voxel(candidates, voxel_m=float(voxel_mm) / 1000.0,
                                       sor_k=20, sor_std_mul=2.0)
        n_raw = int(len(candidates))
    else:
        points = np.asarray(preprocessed_points, dtype=np.float64)
        n_raw = int(n_candidates_raw or 0)
    results = {threshold: {"ok": False, "n_candidates_raw": n_raw}
               for threshold in inlier_thresholds_mm}
    if n_raw < 200:
        for result in results.values():
            result["reason"] = "too_few_peripheral_candidates"
        return results
    for result in results.values():
        result["n_candidates_processed"] = int(len(points))
    if len(points) < 200:
        for result in results.values():
            result["reason"] = "too_few_after_sor_voxel"
        return results
    rng = np.random.default_rng(0)
    best = {threshold: (None, -1) for threshold in inlier_thresholds_mm}
    for _ in range(2000):
        ids = rng.choice(len(points), size=3, replace=False)
        sample = points[ids]
        normal = np.cross(sample[1] - sample[0], sample[2] - sample[0])
        norm = np.linalg.norm(normal)
        if norm < 1e-12:
            continue
        normal = normal / norm
        d = -float(np.dot(normal, sample[0]))
        distances = np.abs(points @ normal + d)
        for threshold in inlier_thresholds_mm:
            count = int(np.count_nonzero(distances <= float(threshold) / 1000.0))
            if count > best[threshold][1]:
                best[threshold] = ((normal.copy(), d), count)
    all_points = grid[valid]
    yy, xx = np.mgrid[0:valid.shape[0], 0:valid.shape[1]]
    x0, x1, y0, y1 = box_xyxy
    for threshold, (plane, count) in best.items():
        info = results[threshold]
        if plane is None:
            info["reason"] = "ransac_failed"
            continue
        plane = plane_impl._orient_to_camera(plane, (0.0, 0.0, 0.0))
        info["initial_inlier_count"] = int(count)
        info["initial_inlier_ratio"] = float(count / len(points))
        for pass_index in range(2):
            normal, d = plane
            select_grid = plane_impl.global_refit_selection_mask(grid, valid, normal, d, 5.0)
            selected = select_grid[valid]
            if int(selected.sum()) < 3:
                info["reason"] = f"refit{pass_index + 1}_too_few"
                plane = None
                break
            info[f"refit{pass_index + 1}_points_used"] = int(selected.sum())
            plane = plane_impl._orient_to_camera(plane_impl._lsq_plane(all_points[selected]), (0.0, 0.0, 0.0))
            normal, d = plane
            distances = all_points @ normal + d
            inliers = np.isfinite(distances) & (np.abs(distances) < 5.0 / 1000.0)
            inlier_mask = np.zeros(valid.shape, dtype=bool)
            inlier_mask[valid] = inliers
            n_inliers = int(inliers.sum())
            info[f"refit{pass_index + 1}_inliers"] = n_inliers
            info[f"refit{pass_index + 1}_ratio"] = float(n_inliers / max(len(all_points), 1))
            info[f"refit{pass_index + 1}_rms_mm"] = (float(np.sqrt(np.mean(distances[inliers] ** 2)) * 1000.0)
                                                       if n_inliers else None)
            for side, side_count in (("left", np.count_nonzero(inlier_mask & (xx < x0))),
                                     ("right", np.count_nonzero(inlier_mask & (xx > x1))),
                                     ("top", np.count_nonzero(inlier_mask & (yy < y0))),
                                     ("bottom", np.count_nonzero(inlier_mask & (yy > y1)))):
                info[f"refit{pass_index + 1}_support_{side}"] = int(side_count)
        if plane is None:
            continue
        normal, d = plane
        info.update({"ok": True, "plane_n": [float(v) for v in normal], "plane_d": float(d),
                     "normal_toward_camera": bool(float(d) >= 0.0),
                     "plane_rms_mm": info.get("refit2_rms_mm"), "inlier_ratio": info.get("refit2_ratio")})
    return results


def voxelize_points(points: np.ndarray, voxel_m: float) -> np.ndarray:
    pts = np.asarray(points, dtype=np.float64)
    keys = np.floor(pts / float(voxel_m)).astype(np.int64)
    _, _, inverse = np.unique(keys, axis=0, return_index=True, return_inverse=True)
    counts = np.bincount(inverse).astype(np.float64)
    out = np.zeros((len(counts), 3), dtype=np.float64)
    for axis in range(3):
        out[:, axis] = np.bincount(inverse, weights=pts[:, axis], minlength=len(counts)) / counts
    return out


def geometry_support_mask(grid_xyz: np.ndarray, valid_mask: np.ndarray, window_px: int,
                          min_valid_points_abs: int = 200) -> np.ndarray:
    """Return the exact finite-support predicate used by compute_local_features, without values."""
    xyz = np.asarray(grid_xyz, dtype=np.float32)
    valid = np.asarray(valid_mask, dtype=bool) & np.all(np.isfinite(xyz), axis=-1)
    nwin = int(window_px) ** 2
    count = np.rint(features_impl._box_average(valid.astype(np.float64), int(window_px)) * nwin)
    means = [features_impl._box_average(np.where(valid, xyz[..., j], 0.0), int(window_px)) * nwin for j in range(3)]
    second_xx = features_impl._box_average(np.where(valid, xyz[..., 0] * xyz[..., 0], 0.0), int(window_px)) * nwin
    second_xy = features_impl._box_average(np.where(valid, xyz[..., 0] * xyz[..., 1], 0.0), int(window_px)) * nwin
    second_yy = features_impl._box_average(np.where(valid, xyz[..., 1] * xyz[..., 1], 0.0), int(window_px)) * nwin
    second_zz = features_impl._box_average(np.where(valid, xyz[..., 2] * xyz[..., 2], 0.0), int(window_px)) * nwin
    denom = np.maximum(count, 1.0)
    mx, my, mz = (means[j] / denom for j in range(3))
    cxx = second_xx / denom - mx * mx
    cxy = second_xy / denom - mx * my
    cyy = second_yy / denom - my * my
    czz = second_zz / denom - mz * mz
    determinant_xy = cxx * cyy - cxy * cxy
    total_variance = cxx + cyy + czz
    return valid & (count >= int(min_valid_points_abs)) & (total_variance > 1e-15) & (determinant_xy > 1e-15)


def verify_threshold_batch_parity() -> dict:
    h = w = 220
    yy, xx = np.mgrid[:h, :w]
    K = np.array([[981.0, 0.0, 110.0], [0.0, 981.0, 110.0], [0.0, 0.0, 1.0]])
    x = (xx - K[0, 2]) / K[0, 0]
    y = (yy - K[1, 2]) / K[1, 1]
    z = 0.70 + 0.035 * x - 0.022 * y + 0.0005 * np.sin(xx / 13) * np.cos(yy / 17)
    valid = np.ones((h, w), dtype=bool)
    valid[90:125, 93:128] = False
    xyz = np.stack((x * z, y * z, z), axis=-1).astype(np.float64)
    fast = fit_plane_aplus_thresholds(xyz, valid, inlier_thresholds_mm=(3, 5, 7), voxel_mm=5,
                                      box_xyxy=(400, 880, 210, 510))
    candidates = plane_impl.select_plane_candidate_points(xyz, valid, (400, 880, 210, 510))
    sor = plane_impl._sor_voxel(candidates, voxel_m=0.0, sor_k=20, sor_std_mul=2.0)
    cached_points = voxelize_points(sor, 0.005)
    cached = fit_plane_aplus_thresholds(xyz, valid, inlier_thresholds_mm=(3, 5, 7), voxel_mm=5,
                                        box_xyxy=(400, 880, 210, 510),
                                        preprocessed_points=cached_points, n_candidates_raw=len(candidates))
    comparisons = []
    exact_fields = ("n_candidates_raw", "n_candidates_processed", "initial_inlier_count",
                    "refit1_points_used", "refit1_inliers", "refit2_points_used", "refit2_inliers",
                    "normal_toward_camera")
    float_fields = ("initial_inlier_ratio", "refit1_ratio", "refit1_rms_mm",
                    "refit2_ratio", "refit2_rms_mm", "plane_d", "plane_rms_mm", "inlier_ratio")
    for threshold in (3, 5, 7):
        direct = fit_plane_aplus(xyz, valid, box_xyxy=(400, 880, 210, 510),
                                 ransac_iters=2000, inlier_mm=threshold, seed=0,
                                 voxel_mm=5, sor_k=20, sor_std_mul=2.0,
                                 refit_passes=2, refit_residual_mm=5.0, min_points=200)
        candidate = fast[threshold]
        cached_candidate = cached[threshold]
        equal = bool(direct.get("ok") == candidate.get("ok"))
        cached_equal = bool(direct.get("ok") == cached_candidate.get("ok"))
        for field in exact_fields:
            equal = equal and direct.get(field) == candidate.get(field)
            cached_equal = cached_equal and direct.get(field) == cached_candidate.get(field)
        for field in float_fields:
            a, b = direct.get(field), candidate.get(field)
            equal = equal and ((a is None and b is None) or
                               (a is not None and b is not None and np.isclose(a, b, rtol=0, atol=1e-12)))
            c = cached_candidate.get(field)
            cached_equal = cached_equal and ((a is None and c is None) or
                                              (a is not None and c is not None and np.isclose(a, c, rtol=0, atol=1e-12)))
        if direct.get("plane_n") is not None and candidate.get("plane_n") is not None:
            equal = equal and bool(np.allclose(direct["plane_n"], candidate["plane_n"], rtol=0, atol=1e-12))
        if direct.get("plane_n") is not None and cached_candidate.get("plane_n") is not None:
            cached_equal = cached_equal and bool(np.allclose(direct["plane_n"], cached_candidate["plane_n"], rtol=0, atol=1e-12))
        equal = equal and cached_equal
        comparisons.append({"threshold_mm": threshold, "exact_parity": bool(equal),
                            "direct_status": "ok" if direct.get("ok") else direct.get("reason"),
                            "batched_status": "ok" if candidate.get("ok") else candidate.get("reason"),
                            "cached_sor_voxel_status": "ok" if cached_candidate.get("ok") else cached_candidate.get("reason"),
                            "cached_sor_voxel_exact": bool(cached_equal)})
    return {"fixture": "synthetic_tilted_plane_with_hole_and_texture", "voxel_mm": 5,
            "ransac_iters": 2000, "seed": 0, "comparisons": comparisons,
            "all_exact": all(row["exact_parity"] for row in comparisons)}


def verify_geometry_support_parity() -> dict:
    h = w = 220
    yy, xx = np.mgrid[:h, :w]
    K = np.array([[981.0, 0.0, 110.0], [0.0, 981.0, 110.0], [0.0, 0.0, 1.0]])
    x = (xx - K[0, 2]) / K[0, 0]
    y = (yy - K[1, 2]) / K[1, 1]
    z = 0.70 + 0.03 * x - 0.02 * y + 0.0004 * np.sin(xx / 9) * np.cos(yy / 11)
    xyz = np.stack((x * z, y * z, z), axis=-1).astype(np.float64)
    valid = np.ones((h, w), dtype=bool)
    valid[80:125, 85:130] = False
    valid[:, ::29] = False
    comparisons = []
    for window in WINDOWS:
        exact = compute_local_features(xyz, valid, [0.03, -0.02, -1.0], 0.70,
                                       window_px=window, min_valid_points_abs=200)["geom_valid"]
        shortcut = geometry_support_mask(xyz, valid, window, min_valid_points_abs=200)
        comparisons.append({"window_px": window, "exact_parity": bool(np.array_equal(exact, shortcut)),
                            "n_exact": int(exact.sum()), "n_support": int(shortcut.sum())})
    return {"fixture": "synthetic_tilted_plane_with_hole_and_missing_depth", "comparisons": comparisons,
            "all_exact": all(row["exact_parity"] for row in comparisons)}


def sigma_rows_for_domain(sigma: np.ndarray, labels: np.ndarray, domain: np.ndarray,
                          source_id: str, T: int, candidate: str, distance_m: float | None) -> list[dict]:
    label = np.asarray(labels, dtype=bool)
    domain = np.asarray(domain, dtype=bool)
    h, w = label.shape
    yy, xx = np.ogrid[:h, :w]
    roi = (xx >= 320) & (xx <= 959) & (yy >= 180) & (yy <= 539)
    outer = (xx < OUTER_EDGE_PX) | (xx >= w - OUTER_EDGE_PX) | (yy < OUTER_EDGE_PX) | (yy >= h - OUTER_EDGE_PX)
    out = []
    categories = [("all", domain), ("positive", domain & label), ("nonpositive", domain & ~label),
                  ("center_roi", domain & roi), ("outer_10pct_edge", domain & outer)]
    for width in (2, 4):
        edge = label & ~ndimage.binary_erosion(
            label, structure=np.ones((3, 3), dtype=bool), iterations=width, border_value=0)
        categories.extend([(f"positive_inner_edge_{width}px", domain & edge),
                           (f"positive_nonedge_{width}px", domain & label & ~edge)])
    for name, mask in categories:
        stats = qstats(sigma[mask])
        out.append({"session_id": source_id, "T": T, "candidate": candidate,
                    "domain": "Veval_common_or_candidate", "subset": name,
                    "distance_nominal_m": distance_m, **stats})
    return out


def file_inventory_hashes() -> dict:
    paths = [ROOT / "kaggle-aplus-pilot/aplus_v2/features.py",
             ROOT / "kaggle-aplus-pilot/aplus_v2/plane.py",
             ROOT / "kaggle-aplus-pilot/aplus_v2/pipeline.py",
             ROOT / "kaggle-aplus-pilot/aplus_v2/qc.py",
             ROOT / "kaggle-aplus-pilot/aplus_v2/templates/manifest_template.csv",
             ROOT / "Paket-4-Agen-ITK-v28/bukti-pilot/config-reference.json",
             ROOT / "Paket-4-Agen-ITK-v28/bukti-pilot/cakupan_dan_imputasi.csv",
             ROOT / "Paket-4-Agen-ITK-v28/bukti-pilot/diagnostik_bidang.csv",
             ROOT / "Paket-4-Agen-ITK-v28/Log-Keputusan-Metodologi-Pasca-Audit.md",
             ROOT / "Paket-4-Agen-ITK-v28/alat/inventaris_lokal.py",
             Path(__file__).resolve()]
    hashes = {str(path.relative_to(ROOT)).replace("\\", "/"): sha256(path) for path in paths}
    prompt = Path.home() / "Downloads/Prompt-Agen-3-Audit-B02-D6-E2-v28.md"
    hashes["external/Prompt-Agen-3-Audit-B02-D6-E2-v28.md"] = sha256(prompt)
    return hashes


def aggregate_by_T(rows: list[dict]) -> list[dict]:
    keys = ("median_depth_mm", "sigma_z_median_mm", "valid_pixels", "sigma_valid_pixels",
            "valid_ratio_center", "valid_ratio_outer10pct_edge",
            "p95_abs_delta_depth_vs_27_mm", "p95_abs_delta_sigma_vs_27_mm")
    out = []
    for T in sorted({int(row["T"]) for row in rows}):
        tr = [row for row in rows if int(row["T"]) == T]
        summary = {"T": T, "n_sessions": len(tr)}
        for key in keys:
            vals = np.asarray([row.get(key, np.nan) for row in tr], dtype=np.float64)
            vals = vals[np.isfinite(vals)]
            summary[f"{key}_n"] = int(vals.size)
            summary[f"{key}_mean_equal_session"] = float(np.mean(vals)) if vals.size else None
            summary[f"{key}_median"] = float(np.median(vals)) if vals.size else None
            summary[f"{key}_q1"] = float(np.percentile(vals, 25)) if vals.size else None
            summary[f"{key}_q3"] = float(np.percentile(vals, 75)) if vals.size else None
            summary[f"{key}_worst_session"] = (max((r for r in tr if np.isfinite(r.get(key, np.nan))),
                                                       key=lambda r: r[key])["session_id"]
                                               if vals.size else "")
        summary["sessions_with_30"] = ";".join(sorted({r["session_id"] for r in tr if T == 30}))
        out.append(summary)
    return out


def draw_figures(b02_rows: list[dict], pair_rows: list[dict], d6_loss_rows: list[dict],
                 d6_sigma_rows: list[dict], e2_rows: list[dict]):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    figs = OUT / "figures"
    figs.mkdir(exist_ok=True)
    pairs = [r for r in pair_rows if r["pair_type"] == "vs_T27" and r["T_a"] != 27]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    for T in sorted({r["T_a"] for r in pairs}):
        vals = [r["p95_abs_delta_depth_mm"] for r in pairs if r["T_a"] == T and r["p95_abs_delta_depth_mm"] is not None]
        if vals:
            ax.scatter([T] * len(vals), vals, alpha=.65, s=22)
            ax.plot([T], [np.median(vals)], marker="D", color="black")
    ax.set(xlabel="Bingkai T dibanding T=27", ylabel="P95 |Δ median depth| (mm)",
           title="B02 · perubahan per sesi pada piksel valid bersama")
    ax.grid(alpha=.2); fig.tight_layout(); fig.savefig(figs / "b02-stabilitas-depth.png", dpi=150); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    for T in sorted({int(r["T"]) for r in b02_rows}):
        vals = [100 * r["sigma_valid_pixels"] / (int(r["height"]) * int(r["width"]))
                for r in b02_rows if int(r["T"]) == T]
        ax.scatter([T] * len(vals), vals, alpha=.65, s=22)
        ax.plot([T], [np.median(vals)], marker="D", color="black")
    ax.set(xlabel="Jumlah bingkai T", ylabel="Piksel dengan σz didukung (%)",
           title="B02 · cakupan σz menurut sesi; simbol hitam = median antarsesi")
    ax.grid(alpha=.2); fig.tight_layout(); fig.savefig(figs / "b02-dukungan-sigma.png", dpi=150); plt.close(fig)

    common = [r for r in d6_loss_rows if r.get("candidate") == "COMMON_SUCCESSFUL_INTERSECTION" and r.get("T") == 27 and r.get("invariant_ok")]
    fig, ax = plt.subplots(figsize=(11, 5))
    xs = np.arange(len(common)); bottom = np.zeros(len(common))
    for key, label in (("loss_outside_active", "Luar crop"), ("loss_invalid_depth", "Depth invalid"),
                       ("loss_outside_range", "Luar rentang Vdepth"), ("loss_unsupported_geometry", "Dukungan geometri")):
        vals = np.array([r[key] for r in common], dtype=float)
        ax.bar(xs, vals, bottom=bottom, label=label); bottom += vals
    ax.set_xticks(xs, [r["session_id"] for r in common]); ax.set_ylabel("Titik GT positif")
    ax.set_title("D6 · kehilangan eksklusif pada T=27, irisan kandidat geometri yang berhasil")
    ax.legend(fontsize=8); fig.tight_layout(); fig.savefig(figs / "d6-kehilangan-T27.png", dpi=150); plt.close(fig)

    med_rows = [r for r in d6_sigma_rows if r.get("T") == 27 and r.get("candidate") == "COMMON_SUCCESSFUL_INTERSECTION"]
    groups = ("positive", "nonpositive", "positive_inner_edge_2px", "positive_nonedge_2px")
    values = [[r["median"] for r in med_rows if r["subset"] == group and r["median"] is not None] for group in groups]
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.boxplot(values, tick_labels=["GT positif", "GT nonpositif", "tepi dalam 2 px", "nontepi positif 2 px"])
    ax.set(ylabel="Median σz per sesi (mm)", title="D6 · ringkasan median sesi pada T=27")
    ax.grid(axis="y", alpha=.2); fig.tight_layout(); fig.savefig(figs / "d6-sigma-session-medians.png", dpi=150); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.6))
    for target in sorted({r["target_type"] for r in e2_rows}):
        subset = [r for r in e2_rows if r["target_type"] == target and r.get("D_mm_P95_minus_P5") is not None]
        if subset:
            axes[0].scatter([r["distance_nominal_m"] for r in subset], [r["D_mm_P95_minus_P5"] for r in subset], label=target, s=24)
            axes[1].scatter([r["distance_nominal_m"] for r in subset], [r["sigma_median_mm"] for r in subset], label=target, s=24)
    axes[0].axhline(5, color="red", linestyle="--", linewidth=1); axes[0].set(xlabel="Jarak nominal (m)", ylabel="D = P95(mₜ)−P5(mₜ) (mm)", title="Drift temporal")
    axes[1].axhline(5, color="red", linestyle="--", linewidth=1)
    axes[1].set_yscale("log")
    axes[1].set(xlabel="Jarak nominal (m)", ylabel="Median σz per piksel (mm; skala log)", title="Variasi temporal")
    axes[0].grid(alpha=.2); axes[1].grid(alpha=.2); axes[1].legend(fontsize=6, loc="best")
    fig.tight_layout(); fig.savefig(figs / "e2-jarak-dan-stabilitas.png", dpi=150); plt.close(fig)


def main():
    started = time.perf_counter()
    resume_finalization = "--resume-finalization" in sys.argv
    resume_after_pilot = "--resume-after-pilot" in sys.argv or resume_finalization
    previous_run = read_json(OUT / "run-manifest.json") if resume_after_pilot and (OUT / "run-manifest.json").is_file() else {}
    run = {"run_id": OUT.name, "started_local": previous_run.get("started_local", datetime.now().astimezone().isoformat(timespec="seconds")),
           "command": f"python -B {str(Path(__file__).resolve().relative_to(ROOT)).replace(chr(92), '/')}",
           "cwd": str(ROOT), "python": sys.version, "platform": platform.platform(),
           "dependencies": {}, "git_commit": "", "local_changes_relevant": [],
           "configuration": {"vdepth": VDEPTH, "prefixes": PREFIXES, "windows_px": WINDOWS,
                             "voxel_mm": [2, 5], "ransac_inlier_mm": [3, 5, 7],
                             "ransac_iters": 2000, "seed": 0, "sor_k": 20,
                             "sor_std_mul": 2.0, "refit_passes": 2, "refit_residual_mm": 5.0,
                             "b2_xyxy_inclusive": B2, "drift_roi_xyxy_inclusive": DRIFT_ROI,
                             "sigma_support": "max(3, ceil(T/2)); ddof=0"},
           "phase_seconds": {}, "status": "running", "source_hashes": file_inventory_hashes()}
    if resume_after_pilot:
        run.update(previous_run)
        run["resume_after_pilot_local"] = datetime.now().astimezone().isoformat(timespec="seconds")
        run["source_hashes"] = file_inventory_hashes()
        resume_flag = "--resume-finalization" if resume_finalization else "--resume-after-pilot"
        run["command"] = f"python -B {str(Path(__file__).resolve().relative_to(ROOT)).replace(chr(92), '/')} {resume_flag}"
        run["status"] = "running_resume_after_pilot"
        run["resume_finalization"] = resume_finalization
    try:
        import scipy
        import matplotlib
        run["dependencies"] = {"numpy": np.__version__, "scipy": scipy.__version__,
                               "matplotlib": matplotlib.__version__, "Pillow": Image.__version__}
    except Exception:
        pass
    try:
        import subprocess
        run["git_commit"] = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                                          check=True, capture_output=True, text=True).stdout.strip()
        status = subprocess.run(["git", "status", "--short", "--", "kaggle-aplus-pilot/aplus_v2/features.py",
                                 "kaggle-aplus-pilot/aplus_v2/plane.py", "kaggle-aplus-pilot/aplus_v2/pipeline.py",
                                 "kaggle-aplus-pilot/aplus_v2/qc.py"], cwd=ROOT, capture_output=True,
                                text=True).stdout.splitlines()
        run["local_changes_relevant"] = status
    except Exception as exc:
        run["git_error"] = str(exc)
    write_json(OUT / "run-manifest.json", run)
    log(f"START {OUT.name}; commit={run['git_commit']}; output={OUT}")
    parity = verify_threshold_batch_parity()
    write_json(OUT / "ransac_threshold_batch_parity.json", parity)
    run["ransac_threshold_batch_parity"] = parity
    if not parity["all_exact"]:
        raise AssertionError("batched_ransac_differs_from_active_fit_plane_aplus")
    support_parity = verify_geometry_support_parity()
    write_json(OUT / "geometry_support_parity.json", support_parity)
    run["geometry_support_parity"] = support_parity
    if not support_parity["all_exact"]:
        raise AssertionError("support_predicate_differs_from_compute_local_features")
    write_json(OUT / "run-manifest.json", run)
    log("Optimized RANSAC and geometry-support parity: exact on synthetic fixtures")

    phase = time.perf_counter()
    inventory, sources = read_source_rows()
    write_csv(OUT / "inventaris.csv", inventory)
    run["phase_seconds"]["inventory_and_hashes"] = time.perf_counter() - phase
    run["inventory_counts"] = {"pilot": sum(r["source_kind"] == "pilot" for r in inventory),
                               "e2": sum(r["source_kind"] == "e2" for r in inventory)}
    write_json(OUT / "run-manifest.json", run)
    log(f"INVENTORY done: {run['inventory_counts']}; {run['phase_seconds']['inventory_and_hashes']:.1f}s")

    ref_path = ROOT / "Paket-4-Agen-ITK-v28/bukti-pilot/config-reference.json"
    ref = read_json(ref_path)
    historical_run_id = ref.get("run_id", "not_recorded")
    plane_cfg = ref["plane"]
    vdepth_cfg = ref["features"]["pilot_vdepth"]
    if any(vdepth_cfg.get(key) != value for key, value in VDEPTH.items()):
        raise AssertionError("embedded_vdepth_must_match_historical_config_reference")
    voxel_candidates = [int(x) for x in plane_cfg["voxel_mm_candidates"]]
    inlier_candidates = [int(x) for x in plane_cfg["ransac_inlier_mm_candidates"]]
    geometry_candidates = [(w, v, r) for w, v, r in itertools.product(WINDOWS, voxel_candidates, inlier_candidates)]

    b02_rows: list[dict] = []
    pair_rows: list[dict] = []
    loss_rows: list[dict] = []
    sigma_rows: list[dict] = []
    plane_rows: list[dict] = []
    session_maps: dict[str, dict] = {}
    b02_session_stats: dict[str, dict[int, dict]] = {}
    d6_failures: list[dict] = []
    start_b02 = time.perf_counter()
    log(f"B02+D6 start: {len(PILOT_IDS)} pilot sessions; 18 geometry configurations per prefix")

    for session_index, sid in enumerate(PILOT_IDS, start=1):
        if resume_after_pilot:
            continue
        source = sources[sid]
        folder = source["folder"]
        info = source["row"]
        if info["input_status"] != "readable" or not info["labels_available"] or not info["label_values_valid"]:
            reason = f"input_or_label_invalid:{info['input_status']}"
            d6_failures.append({"session_id": sid, "reason": reason})
            log(f"SKIP D6 {sid}: {reason}")
            continue
        frames = np.load(folder / "depth_frames.npy", mmap_mode="r", allow_pickle=False)
        labels = np.load(folder / "labels_gt.npy", mmap_mode="r", allow_pickle=False).astype(bool)
        K = np.load(folder / "K.npy", allow_pickle=False)
        unit = "mm"  # pilot manifest declares mm; capture.py confirms raw stack mm.
        counts = [T for T in PREFIXES if T <= frames.shape[0]]
        stats_by_t: dict[int, dict] = {}
        for T in counts:
            stats_by_t[T] = stack_statistics(frames[:T], unit=unit)
        b02_session_stats[sid] = stats_by_t
        for T in counts:
            stats = stats_by_t[T]
            med, sig, support = stats["median_mm"], stats["sigma_z_mm"], stats["support"]
            center_mask = np.zeros(med.shape, dtype=bool); center_mask[180:540, 320:960] = True
            edge_mask = np.zeros(med.shape, dtype=bool)
            edge_mask[:OUTER_EDGE_PX] = True; edge_mask[-OUTER_EDGE_PX:] = True
            edge_mask[:, :OUTER_EDGE_PX] = True; edge_mask[:, -OUTER_EDGE_PX:] = True
            depth_valid = support > 0
            row = {"session_id": sid, "path_rel": info["path_rel"], "T": T,
                   "T_actual": int(frames.shape[0]), "support_min_for_sigma": int(stats["support_min"]),
                   "ddof": 0, "depth_unit": unit,
                   "valid_pixels": int(np.count_nonzero(support > 0)),
                   "valid_ratio": float(np.count_nonzero(support > 0) / support.size),
                   "valid_ratio_center": float(depth_valid[center_mask].mean()),
                   "valid_ratio_outer10pct_edge": float(depth_valid[edge_mask].mean()),
                   "sigma_valid_pixels": int(np.isfinite(sig).sum()),
                   "sigma_valid_ratio": float(np.isfinite(sig).mean()),
                   "sigma_missing_pixels": int(np.count_nonzero(~np.isfinite(sig))),
                   "median_depth_mm": qstats(med)["median"],
                   "median_depth_q1_mm": qstats(med)["q1"], "median_depth_q3_mm": qstats(med)["q3"],
                   "sigma_z_median_mm": qstats(sig)["median"], "sigma_z_q1_mm": qstats(sig)["q1"],
                   "sigma_z_q3_mm": qstats(sig)["q3"], "sigma_z_p95_mm": qstats(sig)["p95"],
                   "height": int(frames.shape[1]), "width": int(frames.shape[2]),
                   "n_positive_gt": int(labels.sum()), "zmed_m": build_vdepth(med, params=VDEPTH)["zmed_m"]}
            if T == frames.shape[0]:
                stored_median = np.load(folder / "depth_median.npy", mmap_mode="r", allow_pickle=False)
                stored_sigma = np.load(folder / "depth_std.npy", mmap_mode="r", allow_pickle=False)
                if stored_median.shape == med.shape and stored_sigma.shape == sig.shape:
                    # capture.py stores median depth in metres and raw-stack sigma in millimetres.
                    stored_median_mm = np.asarray(stored_median, dtype=np.float64) * 1000.0
                    stored_sigma_mm = np.asarray(stored_sigma, dtype=np.float64)
                    med_common = np.isfinite(med) & np.isfinite(stored_median_mm)
                    sig_common = np.isfinite(sig) & np.isfinite(stored_sigma_mm)
                    mdiff = np.abs(med[med_common].astype(np.float64) - stored_median_mm[med_common])
                    sdiff = np.abs(sig[sig_common].astype(np.float64) - stored_sigma_mm[sig_common])
                    row.update({"stored_map_support_match_n_median": int(med_common.sum()),
                                "stored_median_abs_delta_mm": float(np.median(mdiff)) if mdiff.size else None,
                                "stored_median_p95_abs_delta_mm": float(np.percentile(mdiff, 95)) if mdiff.size else None,
                                "stored_sigma_support_match_n": int(sig_common.sum()),
                                "stored_sigma_abs_delta_median_mm": float(np.median(sdiff)) if sdiff.size else None,
                                "stored_sigma_abs_delta_p95_mm": float(np.percentile(sdiff, 95)) if sdiff.size else None})
                else:
                    row["stored_map_comparison_status"] = "shape_mismatch"
            b02_rows.append(row)

        for T in counts:
            stats = stats_by_t[T]
            med, sig = stats["median_mm"], stats["sigma_z_mm"]
            vdepth_result = build_vdepth(med, params=VDEPTH)
            if vdepth_result["zmed_m"] is None:
                d6_failures.append({"session_id": sid, "T": T, "reason": vdepth_result["reason"]})
                continue
            vdepth = vdepth_result["mask"]
            xyz = depth_to_xyz(med / 1000.0, K, max_range_m=10.0)
            plane_by_v_r = {}
            support_by_window: dict[int, np.ndarray] = {}
            first_good_plane = None
            peripheral_candidates = plane_impl.select_plane_candidate_points(xyz, vdepth, B2)
            sor_points = plane_impl._sor_voxel(peripheral_candidates, voxel_m=0.0,
                                                sor_k=int(plane_cfg["sor_k"]),
                                                sor_std_mul=float(plane_cfg["sor_std_mul"]))
            for voxel in voxel_candidates:
                voxel_points = voxelize_points(sor_points, float(voxel) / 1000.0)
                threshold_results = fit_plane_aplus_thresholds(
                    xyz, vdepth, inlier_thresholds_mm=tuple(inlier_candidates), voxel_mm=voxel, box_xyxy=B2,
                    preprocessed_points=voxel_points, n_candidates_raw=len(peripheral_candidates))
                for inlier in inlier_candidates:
                    plane = threshold_results[inlier]
                    plane_by_v_r[(voxel, inlier)] = plane
                    c14 = c14_plane_status(plane)
                    plane_rows.append({"session_id": sid, "T": T, "candidate_plane": f"v{voxel}_r{inlier}",
                                       "voxel_mm": voxel, "ransac_inlier_mm": inlier,
                                       "n_candidates_raw": plane.get("n_candidates_raw"),
                                       "n_candidates_processed": plane.get("n_candidates_processed"),
                                       "fit_status": "ok" if plane.get("ok") else "failed",
                                       "failure_reason": plane.get("reason"), "initial_inlier_ratio": plane.get("initial_inlier_ratio"),
                                       "inlier_ratio": plane.get("inlier_ratio"), "plane_rms_mm": plane.get("plane_rms_mm"),
                                       "normal_toward_camera": plane.get("normal_toward_camera"),
                                       "plane_n": plane.get("plane_n"), "plane_d_m": plane.get("plane_d"),
                                       "refit2_support_left": plane.get("refit2_support_left"),
                                       "refit2_support_right": plane.get("refit2_support_right"),
                                       "refit2_support_top": plane.get("refit2_support_top"),
                                       "refit2_support_bottom": plane.get("refit2_support_bottom"),
                                       "c14_status": c14["status"], "c14_reason": c14["reasons"],
                                       "c14_limits_status": c14["limits_status"],
                                       "optimization": "SOR/voxel cached per voxel; identical RNG triplet sequence across thresholds"})
                    if plane.get("ok") and first_good_plane is None:
                        first_good_plane = plane
            if first_good_plane is not None:
                for window in WINDOWS:
                    support_by_window[window] = geometry_support_mask(xyz, vdepth, window,
                                                                       min_valid_points_abs=200)
            valid = np.isfinite(med) & (med > 0)
            candidate_masks = {}
            for window, voxel, inlier in geometry_candidates:
                candidate = f"w{window}_v{voxel}_r{inlier}"
                plane = plane_by_v_r[(voxel, inlier)]
                if not plane.get("ok") or window not in support_by_window:
                    loss_rows.append({"session_id": sid, "T": T, "candidate": candidate,
                                      "window_px": window, "voxel_mm": voxel, "ransac_inlier_mm": inlier,
                                      "candidate_status": "failed", "failure_reason": plane.get("reason", "no_geometry_support"),
                                      "gt_initial": int(labels.sum()), "gt_after_active": None,
                                      "gt_after_valid_depth": None, "gt_after_range": None, "gt_veval": None,
                                      "coverage": None, "invariant_ok": None,
                                      "c14_status": c14_plane_status(plane)["status"]})
                    continue
                geom = support_by_window[window]
                candidate_masks.setdefault(window, geom)
                losses = stage_loss(labels, active_mask(labels.shape), valid, vdepth, geom)
                n_imp = int(np.count_nonzero((vdepth & geom) & ~np.isfinite(sig)))
                loss_rows.append({"session_id": sid, "T": T, "candidate": candidate,
                                  "window_px": window, "voxel_mm": voxel, "ransac_inlier_mm": inlier,
                                  "candidate_status": "ok", "failure_reason": "",
                                  "support_geometry_pixels": int(geom.sum()), "zmed_m": vdepth_result["zmed_m"],
                                  "c14_status": c14_plane_status(plane)["status"],
                                  "n_sigma_imputation_candidate": n_imp,
                                  "sigma_imputation_fraction_veval": n_imp / losses["n_veval"] if losses["n_veval"] else None,
                                  **losses})
                veval = vdepth & geom
                sigma_rows.extend(sigma_rows_for_domain(sig, labels, vdepth, sid, T, candidate + ":Vdepth", info["meta_distance_nominal_m"]))
                sigma_rows.extend(sigma_rows_for_domain(sig, labels, veval, sid, T, candidate, info["meta_distance_nominal_m"]))

            successful_masks = [support_by_window[w] for w in WINDOWS if w in support_by_window]
            if successful_masks:
                prefixes_masks = {T: successful_masks}
                common_result = audit_d6_prefixes(
                    frames, labels, unit=unit, active_mask=active_mask(labels.shape), vdepth_params=VDEPTH,
                    geometry_masks_by_prefix=prefixes_masks, statistics_by_prefix={T: stats},
                    prefixes=(T,), edge_width_px=2, include_visual_maps=True)
                common = common_result[0]
                common_losses = {"gt_initial": common["n_positive_initial"],
                                 "gt_after_active": common["n_positive_initial"] - common["losses"]["outside_active_area"],
                                 "gt_after_valid_depth": common["n_positive_initial"] - common["losses"]["outside_active_area"] - common["losses"]["invalid_depth"],
                                 "gt_after_range": common["n_positive_initial"] - common["losses"]["outside_active_area"] - common["losses"]["invalid_depth"] - common["losses"]["outside_depth_range"],
                                 "gt_veval": common["n_positive_veval"], "coverage": common["coverage"],
                                 "loss_outside_active": common["losses"]["outside_active_area"],
                                 "loss_invalid_depth": common["losses"]["invalid_depth"],
                                 "loss_outside_range": common["losses"]["outside_depth_range"],
                                 "loss_unsupported_geometry": common["losses"]["unsupported_geometry"],
                                 "n_veval": common["n_veval"], "invariant_ok": True}
                common_veval = common["visual_maps"]["veval"].astype(bool)
                n_imp = int(np.count_nonzero(common_veval & ~np.isfinite(sig)))
                loss_rows.append({"session_id": sid, "T": T, "candidate": "COMMON_SUCCESSFUL_INTERSECTION",
                                  "window_px": "all_successful_windows", "voxel_mm": "all_successful_configs",
                                  "ransac_inlier_mm": "all_successful_configs", "candidate_status": "ok",
                                  "failure_reason": "", "support_geometry_pixels": int(np.count_nonzero(np.logical_and.reduce(successful_masks))),
                                  "zmed_m": vdepth_result["zmed_m"], "c14_status": "unassessed",
                                  "n_sigma_imputation_candidate": n_imp,
                                  "sigma_imputation_fraction_veval": n_imp / common_losses["n_veval"] if common_losses["n_veval"] else None,
                                  **common_losses})
                sigma_rows.extend(sigma_rows_for_domain(sig, labels, common_veval, sid, T,
                                                        "COMMON_SUCCESSFUL_INTERSECTION", info["meta_distance_nominal_m"]))
                if T == 27:
                    session_maps[sid] = {"maps": common["visual_maps"], "sigma": sig.copy(),
                                         "labels": labels.copy(), "zmed_m": vdepth_result["zmed_m"]}
            log(f"D6 {sid} T={T}: plane candidates {sum(bool(p.get('ok')) for p in plane_by_v_r.values())}/6; "
                f"windows {len(support_by_window)}/3; common Veval={common_losses['n_veval'] if successful_masks else 'NA'}")

        # B02 paired changes use the same session and only common finite pixels.
        for T in counts:
            current = stats_by_t[T]
            prev = max((p for p in counts if p < T), default=None)
            if prev is not None:
                pstats = pair_stats(stats_by_t[prev], current)
                pair_rows.append({"session_id": sid, "pair_type": "previous_prefix", "T_a": prev, "T_b": T, **pstats})
            ref = stats_by_t.get(27)
            if ref is not None:
                if T == 27:
                    pair = {"n_common_depth": int(np.isfinite(ref["median_mm"]).sum()),
                            "median_abs_delta_depth_mm": 0.0, "p95_abs_delta_depth_mm": 0.0,
                            "n_common_sigma": int(np.isfinite(ref["sigma_z_mm"]).sum()),
                            "median_abs_delta_sigma_mm": 0.0, "p95_abs_delta_sigma_mm": 0.0,
                            "median_signed_delta_sigma_mm": 0.0,
                            "support_valid_pixels_a": int(np.isfinite(ref["median_mm"]).sum()),
                            "support_valid_pixels_b": int(np.isfinite(ref["median_mm"]).sum()),
                            "support_sigma_pixels_a": int(np.isfinite(ref["sigma_z_mm"]).sum()),
                            "support_sigma_pixels_b": int(np.isfinite(ref["sigma_z_mm"]).sum()),
                            "common_depth_fraction_of_grid": float(np.isfinite(ref["median_mm"]).mean()),
                            "common_sigma_fraction_of_grid": float(np.isfinite(ref["sigma_z_mm"]).mean())}
                else:
                    pair = pair_stats(ref, current)
                pair_rows.append({"session_id": sid, "pair_type": "vs_T27", "T_a": 27, "T_b": T,
                                  "is_identity_reference": T == 27, **pair})

        # Attach T=27 comparison metrics to session rows for equal-session summaries.
        ref_pairs = {r["T_b"]: r for r in pair_rows if r["session_id"] == sid and r["pair_type"] == "vs_T27"}
        for row in b02_rows:
            if row["session_id"] == sid:
                pr = ref_pairs.get(row["T"])
                row["p95_abs_delta_depth_vs_27_mm"] = pr.get("p95_abs_delta_depth_mm") if pr else None
                row["p95_abs_delta_sigma_vs_27_mm"] = pr.get("p95_abs_delta_sigma_mm") if pr else None
        write_csv(OUT / "b02_per_sesi_T.csv", b02_rows)
        write_csv(OUT / "b02_pasangan.csv", pair_rows)
        write_csv(OUT / "d6_kehilangan.csv", loss_rows)
        write_csv(OUT / "d6_sigma.csv", sigma_rows)
        write_csv(OUT / "d6_plane_candidates.csv", plane_rows)
        log(f"SESSION {session_index}/{len(PILOT_IDS)} {sid} complete; checkpoints written")

    if resume_after_pilot:
        b02_rows = read_csv_rows(OUT / "b02_per_sesi_T.csv")
        pair_rows = read_csv_rows(OUT / "b02_pasangan.csv")
        loss_rows = read_csv_rows(OUT / "d6_kehilangan.csv")
        sigma_rows = read_csv_rows(OUT / "d6_sigma.csv")
        plane_rows = read_csv_rows(OUT / "d6_plane_candidates.csv")
        d6_failures = read_json(OUT / "d6_failures.json").get("failures", [])
        for row in sigma_rows:
            row["domain"] = ("Vdepth" if str(row.get("candidate", "")).endswith(":Vdepth") else
                             "Veval_common" if row.get("candidate") == "COMMON_SUCCESSFUL_INTERSECTION" else "Veval_candidate")
        write_csv(OUT / "d6_sigma.csv", sigma_rows)
        progress = (OUT / "progress.log").read_text(encoding="utf-8", errors="replace").splitlines()
        completion_indexes = [i for i, line in enumerate(progress) if "SESSION 11/11 L14 complete" in line]
        completion_index = completion_indexes[-1] if completion_indexes else -1
        start_indexes = [i for i, line in enumerate(progress[:completion_index + 1]) if " B02+D6 start:" in line]
        first = progress[start_indexes[-1]].split(" ", 1)[0] if start_indexes else None
        last = progress[completion_index].split(" ", 1)[0] if completion_index >= 0 else None
        if first and last:
            run["phase_seconds"]["b02_d6"] = (datetime.fromisoformat(last) - datetime.fromisoformat(first)).total_seconds()
    else:
        run["phase_seconds"]["b02_d6"] = time.perf_counter() - start_b02
    write_csv(OUT / "b02_ringkasan_per_T.csv", aggregate_by_T(b02_rows))
    write_json(OUT / "d6_failures.json", {"failures": d6_failures})

    # Reconcile against historical r4.3; inputs remain read-only.
    phase = time.perf_counter()
    hist_path = ROOT / "Paket-4-Agen-ITK-v28/bukti-pilot/cakupan_dan_imputasi.csv"
    with hist_path.open("r", newline="", encoding="utf-8-sig") as stream:
        historical = {row["sesi"]: row for row in csv.DictReader(stream)}
    full_rows = {r["session_id"]: r for r in b02_rows if int(r["T"]) == int(r["T_actual"])}
    common_rows = {r["session_id"]: r for r in loss_rows if r["candidate"] == "COMMON_SUCCESSFUL_INTERSECTION" and int(r["T"]) == 27}
    reconciliation = []
    for sid in PILOT_IDS:
        old = historical.get(sid, {})
        new = full_rows.get(sid, {})
        common = common_rows.get(sid, {})
        old_vd = int(old["Vdepth"]) if old else None
        old_ve = int(old["Veval"]) if old else None
        old_gt = int(old["gt_positive"]) if old else None
        old_gt_ve = int(old["veval_positive"]) if old else None
        reconciliation.append({"session_id": sid, "historical_run_id": historical_run_id,
                               "historical_Vdepth": old_vd, "current_Vdepth_fullT": None,
                               "delta_Vdepth": None, "historical_Veval": old_ve,
                               "current_common_Veval_T27": common.get("n_veval"),
                               "delta_Veval_T27_vs_historical": (common.get("n_veval") - old_ve) if old_ve is not None and common.get("n_veval") is not None else None,
                               "historical_gt_positive": old_gt, "historical_veval_positive": old_gt_ve,
                               "historical_gt_outside_Veval": (old_gt - old_gt_ve) if old_gt is not None and old_gt_ve is not None else None,
                               "current_gt_initial_T27": common.get("gt_initial"), "current_gt_veval_T27": common.get("gt_veval"),
                               "current_gt_outside_Veval_T27": (common.get("gt_initial") - common.get("gt_veval")) if common.get("gt_initial") is not None and common.get("gt_veval") is not None else None,
                               "historical_sigma_imputation_n": int(old["imputasi_sigma_n"]) if old else None,
                               "current_sigma_imputation_n_T27": common.get("n_sigma_imputation_candidate"),
                               "current_stored_median_abs_delta_mm": new.get("stored_median_abs_delta_mm"),
                               "current_stored_sigma_abs_delta_median_mm": new.get("stored_sigma_abs_delta_median_mm"),
                               "reconciliation_note": "historical totals reported as-is; current candidate intersection is diagnostic"})
    write_csv(OUT / "rekonsiliasi_r43.csv", reconciliation)
    # Fill current Vdepth values from the exact historical Vdepth construction at the full stack.
    for row in reconciliation:
        sid = row["session_id"]
        folder = sources[sid]["folder"]
        frames = np.load(folder / "depth_frames.npy", mmap_mode="r", allow_pickle=False)
        full = stack_statistics(frames, unit="mm")
        vd = build_vdepth(full["median_mm"], params=VDEPTH)["mask"]
        row["current_Vdepth_fullT"] = int(vd.sum())
        row["delta_Vdepth"] = int(vd.sum()) - row["historical_Vdepth"] if row["historical_Vdepth"] is not None else None
    write_csv(OUT / "rekonsiliasi_r43.csv", reconciliation)
    run["phase_seconds"]["r43_reconciliation"] = time.perf_counter() - phase

    if resume_after_pilot and not resume_finalization:
        for sid in PILOT_IDS:
            source = sources[sid]
            info = source["row"]
            if info["input_status"] != "readable" or not info["labels_available"] or not info["label_values_valid"]:
                continue
            frames = np.load(source["folder"] / "depth_frames.npy", mmap_mode="r", allow_pickle=False)
            labels = np.load(source["folder"] / "labels_gt.npy", mmap_mode="r", allow_pickle=False).astype(bool)
            stats = stack_statistics(frames[:27], unit="mm")
            vdepth_result = build_vdepth(stats["median_mm"], params=VDEPTH)
            if vdepth_result["zmed_m"] is None:
                continue
            xyz = depth_to_xyz(stats["median_mm"] / 1000.0, np.load(source["folder"] / "K.npy", allow_pickle=False), max_range_m=10.0)
            masks = [geometry_support_mask(xyz, vdepth_result["mask"], window, 200) for window in WINDOWS]
            common = audit_d6_prefixes(frames, labels, unit="mm", active_mask=active_mask(labels.shape),
                                       vdepth_params=VDEPTH, geometry_masks_by_prefix={27: masks},
                                       statistics_by_prefix={27: stats}, prefixes=(27,), include_visual_maps=True)[0]
            session_maps[sid] = {"maps": common["visual_maps"], "sigma": stats["sigma_z_mm"],
                                 "labels": labels, "zmed_m": vdepth_result["zmed_m"]}

    # E2: all raw stacks are summarized; historical status and analysis eligibility remain separate.
    phase = time.perf_counter()
    e2_rows: list[dict] = []
    e2_frame_rows: list[dict] = []
    e2_plane_rows: list[dict] = []
    if resume_finalization:
        e2_rows = read_csv_rows(OUT / "e2_per_rekaman.csv")
        e2_frame_rows = read_csv_rows(OUT / "e2_per_frame.csv")
        e2_plane_rows = read_csv_rows(OUT / "e2_plane_candidates.csv")
        run["phase_seconds"]["e2"] = None
    e2_source_ids = [] if resume_finalization else sorted(x for x in sources if x.startswith("datar_"))
    for source_id in e2_source_ids:
        source = sources[source_id]
        folder, inv = source["folder"], source["row"]
        if not inv["analysis_temporal_eligible"]:
            e2_rows.append({"source_id": source_id, "status_historical": inv["historical_status"],
                            "eligible_temporal": False, "error": inv["input_status"]})
            continue
        frames = np.load(folder / "depth_frames.npy", mmap_mode="r", allow_pickle=False)
        K = np.load(folder / "K.npy", allow_pickle=False)
        unit = "mm"
        stats = stack_statistics(frames, unit=unit)
        per_frame_valid = []
        frame_medians = []
        for index in range(frames.shape[0]):
            frame = np.asarray(frames[index], dtype=np.float32)
            valid = np.isfinite(frame) & (frame > 0)
            per_frame_valid.append(float(valid.mean()))
            roi = frame[180:540, 320:960]
            rv = roi[np.isfinite(roi) & (roi > 0)]
            med = float(np.median(rv)) if rv.size else None
            frame_medians.append(med)
            e2_frame_rows.append({"source_id": source_id, "frame_index_zero_based": index,
                                  "valid_ratio": per_frame_valid[-1], "center_roi_median_mm": med})
        valid_frame_meds = np.asarray([x for x in frame_medians if x is not None], dtype=float)
        drift = drift_metrics_mm(frames, unit=unit, roi_xyxy=DRIFT_ROI)
        sigma_stats = qstats(stats["sigma_z_mm"])
        depth_valid_map = np.isfinite(stats["median_mm"]) & (stats["median_mm"] > 0)
        stored_median = np.load(folder / "depth_median.npy", mmap_mode="r", allow_pickle=False) if (folder / "depth_median.npy").is_file() else None
        stored_sigma = np.load(folder / "depth_std.npy", mmap_mode="r", allow_pickle=False) if (folder / "depth_std.npy").is_file() else None
        stored_median_delta = stored_sigma_delta = None
        if stored_median is not None and stored_median.shape == stats["median_mm"].shape:
            common = np.isfinite(stats["median_mm"]) & np.isfinite(stored_median)
            delta = np.abs(stats["median_mm"][common].astype(np.float64) - np.asarray(stored_median[common], dtype=np.float64) * 1000.0)
            stored_median_delta = float(np.median(delta)) if delta.size else None
        if stored_sigma is not None and stored_sigma.shape == stats["sigma_z_mm"].shape:
            common = np.isfinite(stats["sigma_z_mm"]) & np.isfinite(stored_sigma)
            delta = np.abs(stats["sigma_z_mm"][common].astype(np.float64) - np.asarray(stored_sigma[common], dtype=np.float64))
            stored_sigma_delta = float(np.median(delta)) if delta.size else None
        center = np.zeros(stats["sigma_z_mm"].shape, dtype=bool); center[180:540, 320:960] = True
        edge = np.zeros(stats["sigma_z_mm"].shape, dtype=bool)
        edge[:OUTER_EDGE_PX] = True; edge[-OUTER_EDGE_PX:] = True
        edge[:, :OUTER_EDGE_PX] = True; edge[:, -OUTER_EDGE_PX:] = True
        center_sigma = qstats(stats["sigma_z_mm"][center])
        edge_sigma = qstats(stats["sigma_z_mm"][edge])
        depth_pixels = stats["median_mm"][np.isfinite(stats["median_mm"]) & (stats["median_mm"] > 0)]
        target_type, plane_scope, _, _ = TARGET_INFO[source_id]
        row = {"source_id": source_id, "path_rel": inv["path_rel"],
               "status_historical": inv["historical_status"], "status_reason_historical": inv["historical_status_reason"],
               "eligible_temporal": True, "eligible_plane": bool(inv.get("analysis_plane_eligible")),
               "plane_scope": plane_scope, "target_type": target_type,
               "distance_nominal_m": inv["meta_distance_nominal_m"],
               "sensor_median_depth_mm": float(np.median(depth_pixels)) if depth_pixels.size else None,
               "sensor_depth_p05_mm": float(np.percentile(depth_pixels, 5)) if depth_pixels.size else None,
               "sensor_depth_p95_mm": float(np.percentile(depth_pixels, 95)) if depth_pixels.size else None,
               "T": int(frames.shape[0]), "fps": inv["fps"], "height": int(frames.shape[1]), "width": int(frames.shape[2]),
               "valid_ratio_frame_median": float(np.median(per_frame_valid)),
               "valid_ratio_center_Tfull": float(depth_valid_map[center].mean()),
               "valid_ratio_outer10pct_edge_Tfull": float(depth_valid_map[edge].mean()),
               "valid_ratio_frame_q1": float(np.percentile(per_frame_valid, 25)),
               "valid_ratio_frame_q3": float(np.percentile(per_frame_valid, 75)),
               "valid_frames": int(np.count_nonzero(np.isfinite(valid_frame_meds))),
               "empty_frames": int(len(frame_medians) - np.count_nonzero(np.isfinite(valid_frame_meds))),
               "center_roi_xyxy_inclusive": DRIFT_ROI, "center_frame_median_p05_mm": float(np.percentile(valid_frame_meds, 5)) if valid_frame_meds.size else None,
               "center_frame_median_p95_mm": float(np.percentile(valid_frame_meds, 95)) if valid_frame_meds.size else None,
               "D_mm_P95_minus_P5": drift["D_mm"], "signed_last_minus_first_mm": drift["end_start_mm"],
               "frame_medians_mm_json": frame_medians,
               "sigma_support_min": stats["support_min"], "sigma_valid_pixels": sigma_stats["n"],
               "sigma_q1_mm": sigma_stats["q1"], "sigma_median_mm": sigma_stats["median"],
               "sigma_q3_mm": sigma_stats["q3"], "sigma_iqr_mm": sigma_stats["iqr"], "sigma_p95_mm": sigma_stats["p95"],
               "sigma_center_roi_median_mm": center_sigma["median"], "sigma_center_roi_q1_mm": center_sigma["q1"],
               "sigma_center_roi_q3_mm": center_sigma["q3"], "sigma_outer10pct_median_mm": edge_sigma["median"],
               "sigma_outer10pct_q1_mm": edge_sigma["q1"], "sigma_outer10pct_q3_mm": edge_sigma["q3"],
               "frame_median_depth_iqr_mm": float(np.percentile(valid_frame_meds, 75) - np.percentile(valid_frame_meds, 25)) if valid_frame_meds.size else None,
               "stored_median_abs_delta_median_mm": stored_median_delta,
               "stored_sigma_abs_delta_median_mm": stored_sigma_delta,
               "rgb_available": inv["rgb_available"], "K_valid": inv["K_valid"],
               "extended_disparity": inv["stereo_config"].get("extended_disparity") if isinstance(inv["stereo_config"], dict) else None,
               "stereo_config_signature": json_cell(inv["stereo_config"]),
               "nominal_minus_sensor_median_mm": (float(inv["meta_distance_nominal_m"])*1000 - float(np.median(depth_pixels))) if depth_pixels.size and inv["meta_distance_nominal_m"] is not None else None,
               "status_5mm_D_exceeds": bool(drift["D_mm"] is not None and drift["D_mm"] > 5.0)}
        e2_rows.append(row)
        if row["eligible_plane"] and inv["K_valid"]:
            vdepth = build_vdepth(stats["median_mm"], params=VDEPTH)
            if vdepth["zmed_m"] is None:
                e2_plane_rows.append({"source_id": source_id, "fit_status": "not_run", "reason": "vdepth_reference_unavailable"})
            else:
                xyz = depth_to_xyz(stats["median_mm"] / 1000.0, K, max_range_m=10.0)
                plane = fit_plane_aplus(xyz, vdepth["mask"], box_xyxy=B2, ransac_iters=2000,
                                        inlier_mm=5.0, seed=0, voxel_mm=5.0, sor_k=20,
                                        sor_std_mul=2.0, refit_passes=2, refit_residual_mm=5.0,
                                        min_points=200)
                c14 = c14_plane_status(plane)
                n = np.asarray(plane.get("plane_n", [np.nan]*3), dtype=float)
                tilt = float(np.degrees(np.arccos(np.clip(abs(n[2]), 0, 1)))) if np.all(np.isfinite(n)) else None
                e2_plane_rows.append({"source_id": source_id, "target_type": target_type,
                                      "plane_scope": plane_scope, "voxel_mm": 5, "ransac_inlier_mm": 5,
                                      "ransac_iters": 2000, "seed": 0, "fit_status": "ok" if plane.get("ok") else "failed",
                                      "failure_reason": plane.get("reason"), "initial_inlier_ratio": plane.get("initial_inlier_ratio"),
                                      "inlier_ratio": plane.get("inlier_ratio"), "plane_rms_mm": plane.get("plane_rms_mm"),
                                      "plane_normal": plane.get("plane_n"), "plane_d_m": plane.get("plane_d"),
                                      "normal_toward_camera": plane.get("normal_toward_camera"),
                                      "apparent_plane_angle_to_optical_axis_deg": tilt,
                                      "refit2_support_left": plane.get("refit2_support_left"),
                                      "refit2_support_right": plane.get("refit2_support_right"),
                                      "refit2_support_top": plane.get("refit2_support_top"),
                                      "refit2_support_bottom": plane.get("refit2_support_bottom"),
                                      "c14_status": c14["status"], "c14_reason": c14["reasons"],
                                      "c14_limits_status": c14["limits_status"],
                                      "physical_tripod_tilt_measured": False})
        if len(e2_rows) % 4 == 0:
            write_csv(OUT / "e2_per_rekaman.csv", e2_rows)
            write_csv(OUT / "e2_per_frame.csv", e2_frame_rows)
            write_csv(OUT / "e2_plane_candidates.csv", e2_plane_rows)
            log(f"E2 checkpoint {len(e2_rows)}/22 {source_id}")
    write_csv(OUT / "e2_per_rekaman.csv", e2_rows)
    write_csv(OUT / "e2_per_frame.csv", e2_frame_rows)
    write_csv(OUT / "e2_plane_candidates.csv", e2_plane_rows)

    # Compare the T-full plane diagnostics to the earlier r4.3 table without forcing parity.
    old_plane_path = ROOT / "Paket-4-Agen-ITK-v28/bukti-pilot/diagnostik_bidang.csv"
    with old_plane_path.open("r", newline="", encoding="utf-8-sig") as stream:
        old_planes = list(csv.DictReader(stream))
    new_full_plane = {(r["session_id"], int(r["voxel_mm"]), int(r["ransac_inlier_mm"])): r
                      for r in plane_rows if int(r["T"]) == int(sources[r["session_id"]]["row"]["T_actual"])}
    plane_reconciliation = []
    for old in old_planes:
        candidate = old.get("kandidat", "")
        try:
            parts = candidate.split("_")
            old_window = int(parts[0][1:])
            voxel = int(parts[1][1:])
            inlier = int(parts[2][1:])
        except (ValueError, IndexError):
            plane_reconciliation.append({"session_id": old.get("sesi"), "old_candidate": candidate,
                                         "status": "candidate_id_unparsed"})
            continue
        new = new_full_plane.get((old.get("sesi", ""), voxel, inlier), {})
        plane_reconciliation.append({"session_id": old.get("sesi"), "old_candidate": candidate,
                                     "window_px_old": old_window, "voxel_mm": voxel, "ransac_inlier_mm": inlier,
                                     "old_ok": old.get("ok"), "current_fit_status": new.get("fit_status"),
                                     "old_plane_rms_mm": old.get("plane_rms_mm"),
                                     "current_plane_rms_mm": new.get("plane_rms_mm"),
                                     "old_inlier_ratio": old.get("inlier_ratio"),
                                     "current_inlier_ratio": new.get("inlier_ratio"),
                                     "old_n_candidates_raw": old.get("n_candidates_raw"),
                                     "current_n_candidates_raw": new.get("n_candidates_raw"),
                                     "comparison_note": "same parameter labels only; code/data path parity must be checked before interpreting deltas"})
    write_csv(OUT / "rekonsiliasi_bidang_r43.csv", plane_reconciliation)
    if not resume_finalization:
        run["phase_seconds"]["e2"] = time.perf_counter() - phase

    # Equal-record summaries. Unknown historical status is retained and never converted to valid.
    summary_rows = []
    for key, value in (("distance_nominal_m", sorted({r.get("distance_nominal_m") for r in e2_rows if r.get("distance_nominal_m") is not None})),
                       ("target_type", sorted({r.get("target_type") for r in e2_rows if r.get("target_type")})),
                       ("extended_disparity", sorted({r.get("extended_disparity") for r in e2_rows if r.get("extended_disparity") is not None})),
                       ("stereo_config_signature", sorted({r.get("stereo_config_signature") for r in e2_rows if r.get("stereo_config_signature")}))):
        for group in value:
            rows = [r for r in e2_rows if r.get(key) == group and r.get("D_mm_P95_minus_P5") is not None]
            for metric in ("D_mm_P95_minus_P5", "sigma_median_mm", "sigma_p95_mm", "valid_ratio_frame_median"):
                vals = np.asarray([r[metric] for r in rows if r.get(metric) is not None], dtype=float)
                summary_rows.append({"group_by": key, "group_value": group, "metric": metric,
                                     "n_records": int(vals.size), "mean_equal_record": float(vals.mean()) if vals.size else None,
                                     "median": float(np.median(vals)) if vals.size else None,
                                     "q1": float(np.percentile(vals,25)) if vals.size else None,
                                     "q3": float(np.percentile(vals,75)) if vals.size else None,
                                     "record_ids": ";".join(r["source_id"] for r in rows)})
    write_csv(OUT / "e2_ringkasan_kelompok.csv", summary_rows)
    write_csv(OUT / "b02_per_sesi_T.csv", b02_rows)
    write_csv(OUT / "b02_pasangan.csv", pair_rows)
    write_csv(OUT / "d6_kehilangan.csv", loss_rows)
    write_csv(OUT / "d6_sigma.csv", sigma_rows)
    write_csv(OUT / "d6_plane_candidates.csv", plane_rows)
    write_csv(OUT / "e2_per_rekaman.csv", e2_rows)
    write_csv(OUT / "e2_per_frame.csv", e2_frame_rows)
    write_csv(OUT / "e2_plane_candidates.csv", e2_plane_rows)

    # Reuse the common T=27 maps for a per-session loss-cause + sigma visualization.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    phase = time.perf_counter()
    for sid, item in session_maps.items():
        maps, sig, labels = item["maps"], item["sigma"], item["labels"]
        cause = np.zeros(labels.shape, dtype=np.uint8)
        initial = labels.astype(bool)
        active = maps["active_mask"].astype(bool)
        vdepth = maps["vdepth_mask"].astype(bool)
        veval = maps["veval"].astype(bool)
        cause[initial & active & veval] = 1
        cause[initial & ~active] = 2
        valid = maps["depth_valid"].astype(bool)
        cause[initial & active & ~valid] = 3
        cause[initial & active & valid & ~vdepth] = 4
        cause[initial & vdepth & ~veval] = 5
        fig, axes = plt.subplots(1, 2, figsize=(11, 4.3))
        axes[0].imshow(cause, vmin=0, vmax=5, cmap="tab10", interpolation="nearest")
        axes[0].set_title(f"{sid} · sebab kehilangan GT (T=27)")
        axes[0].set_xlabel("x piksel"); axes[0].set_ylabel("y piksel")
        image = axes[1].imshow(np.ma.masked_invalid(sig), cmap="viridis", vmin=0, vmax=np.nanpercentile(sig, 95))
        axes[1].set_title("σz populasi (mm), sebelum imputasi")
        fig.colorbar(image, ax=axes[1], fraction=.046, pad=.04)
        fig.tight_layout(); fig.savefig(OUT / "figures" / f"d6-peta-{sid}-T27.png", dpi=130); plt.close(fig)

    draw_figures(b02_rows, pair_rows, loss_rows, sigma_rows, e2_rows)
    run["phase_seconds"]["visualizations"] = time.perf_counter() - phase
    hash_columns = {"depth_frames": "sha256_depth_frames", "K": "sha256_K", "labels_gt": "sha256_labels",
                    "meta": "sha256_meta", "config": "sha256_config", "rgb": "sha256_rgb",
                    "depth_median": "sha256_stored_median", "depth_std": "sha256_stored_sigma",
                    "labels_gt_json": "sha256_label_json"}
    hash_recheck = []
    changed = []
    for inv in inventory:
        folder = ROOT / Path(inv["path_rel"])
        for stem, column in hash_columns.items():
            filename = {"labels_gt": "labels_gt.npy", "labels_gt_json": "labels_gt.json",
                        "depth_median": "depth_median.npy", "depth_std": "depth_std.npy"}.get(stem, stem + (".npy" if stem in {"depth_frames", "K"} else ".json" if stem in {"meta", "config"} else ".png"))
            initial = inv.get(column)
            if initial is None:
                continue
            current = sha256(folder / filename)
            same = initial == current
            hash_recheck.append({"source_id": inv["source_id"], "path_rel": inv["path_rel"],
                                 "file": filename, "sha256_initial": initial,
                                 "sha256_after_audit": current, "unchanged": same})
            if not same:
                changed.append(f"{inv['path_rel']}/{filename}")
    write_csv(OUT / "input_hash_recheck.csv", hash_recheck)
    run["input_hashes_unchanged"] = not changed
    run["changed_input_paths"] = changed
    run["phase_seconds"]["total_until_report"] = (None if resume_finalization else time.perf_counter() - started)
    if resume_finalization:
        run["phase_seconds"]["finalization_process"] = time.perf_counter() - started
    run["timing_note"] = ("B02+D6 duration uses last successful start and final session checkpoint. E2 duration was not persisted before a figure-schema error; outputs were complete. Finalization duration is per final process only." if resume_finalization else "")
    run["finished_local"] = datetime.now().astimezone().isoformat(timespec="seconds")
    run["status"] = "completed_outputs_pending_report"
    run["counts"] = {"pilot_rows": len({r["session_id"] for r in b02_rows}),
                     "b02_rows": len(b02_rows), "b02_pairs": len(pair_rows),
                     "d6_candidate_and_common_rows": len(loss_rows), "d6_sigma_rows": len(sigma_rows),
                     "e2_rows": len(e2_rows), "e2_plane_rows": len(e2_plane_rows),
                     "d6_failures": len(d6_failures)}
    run["output_files"] = sorted(str(p.relative_to(OUT)).replace("\\", "/") for p in OUT.rglob("*") if p.is_file())
    write_json(OUT / "run-manifest.json", run)
    log(f"DONE {run['counts']}; seconds={run['phase_seconds']}")


if __name__ == "__main__":
    main()
