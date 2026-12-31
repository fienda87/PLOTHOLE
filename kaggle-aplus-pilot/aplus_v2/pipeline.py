from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import time
from pathlib import Path
from typing import Callable

import numpy as np

from .baseline import baseline_depth_mask, largest_component_pp
from .cache import hash_dict
from .config import candidates, MAIN_BASELINE_THRESHOLDS_MM, MAIN_MODEL_THRESHOLDS, main_parameters_ready
from .dataio import load_session_arrays, read_metadata, safe_session_path
from .features import build_veval, build_vdepth, compute_local_features, drift_metrics_mm, stack_statistics, coverage_report
from .io_utils import atomic_npz, atomic_write_json, sha256_file
from .manifest import MANIFEST_IDENTITY_VERSION
from .metrics import (score_binary, average_precision_continuous, depth_compare_mm,
                      summarize_h05, false_positive_rate)
from .modeling import fit_logistic_irls, predict_proba, standardize_fit, standardize_apply, impute_sigma_train, impute_sigma_apply
from .plane import depth_to_xyz, fit_plane_aplus
from .qc import c14_plane_status
from .sampling import stratified_sample_indices, main_train_sample_indices, indices_hash
from .resources import peak_rss_mb
from .security import ExecutionPermit

MODEL_COLS = {"M1": [0], "M2": [0, 1, 2, 3], "M3": [0, 4], "M4": [0, 1, 2, 3, 4]}
FEATURES_VERSION = "aplus_v2-kaggle-r4.1"


def candidate_name(c: dict) -> str:
    return f"w{int(c['window_px'])}_v{int(c['voxel_mm'])}_r{int(c['ransac_inlier_mm'])}"


def select_main_geometry(candidate_rows: list[dict]) -> dict:
    """Select by equal-scene raw IoU; only confirmed candidate failures may be excluded."""
    eligible = []
    common_scene_ids = None
    for row in candidate_rows:
        failure = row.get("failure")
        if failure and row.get("failure_scope") != "candidate_specific":
            raise ValueError(f"unclassified_candidate_failure_blocks_selection:{row.get('candidate')}")
        if failure:
            continue
        scenes = row.get("positive_scene_scores", {})
        if not scenes:
            continue
        ids = set(scenes)
        if common_scene_ids is None:
            common_scene_ids = ids
        elif ids != common_scene_ids:
            raise ValueError("candidate_positive_scene_sets_not_comparable")
        per_scene = []
        for sid, model_scores in scenes.items():
            if set(model_scores) != {"M1", "M2", "M3", "M4"}:
                raise ValueError(f"candidate_model_scores_incomplete:{row.get('candidate')}:{sid}")
            vals = [float(model_scores[m]) for m in ("M1", "M2", "M3", "M4")]
            if not np.isfinite(vals).all():
                raise ValueError(f"candidate_iou_undefined:{row.get('candidate')}:{sid}")
            per_scene.append(float(np.mean(vals)))
        c = row["candidate"]
        eligible.append((float(np.mean(per_scene)), int(c["window_px"]), int(c["voxel_mm"]),
                         int(c["ransac_inlier_mm"]), row))
    if not eligible:
        raise ValueError("no_eligible_geometry_candidate")
    eligible.sort(key=lambda x: (-x[0], x[1], x[2], x[3]))
    score, _, _, _, chosen = eligible[0]
    return {"candidate": chosen["candidate"], "score": score,
            "n_positive_scenes": len(chosen["positive_scene_scores"]),
            "eligible_candidate_count": len(eligible)}


def select_main_baseline_threshold(rows: dict[int, dict[str, float]]) -> dict:
    return _select_threshold(rows, MAIN_BASELINE_THRESHOLDS_MM, target=5)


def select_main_model_threshold(rows: dict[int, dict[str, float]]) -> dict:
    selected = _select_threshold(rows, MAIN_MODEL_THRESHOLDS, target=50)
    return {**selected, "threshold_hundredths": selected["threshold"],
            "threshold": selected["threshold"] / 100.0}


def _select_threshold(rows, thresholds, *, target):
    scene_sets = []
    scored = []
    for threshold in thresholds:
        values = rows.get(threshold)
        if not isinstance(values, dict) or not values:
            raise ValueError(f"threshold_scores_missing_or_unpaired:{threshold}")
        if any(not np.isfinite(float(value)) for value in values.values()):
            raise ValueError(f"threshold_score_undefined:{threshold}")
        scene_sets.append(set(values))
        scored.append((float(np.mean(list(values.values()))), int(threshold), len(values)))
    if any(scene_ids != scene_sets[0] for scene_ids in scene_sets[1:]):
        raise ValueError("threshold_scene_sets_not_comparable")
    if not scored:
        raise ValueError("no_defined_validation_iou")
    top = max(x[0] for x in scored)
    tied = [x for x in scored if x[0] == top]
    _, threshold, n = min(tied, key=lambda x: (abs(x[1] - target), x[1]))
    return {"threshold": threshold, "mean_iou": top, "n": n, "ties_exact": len(tied)}


def main_output_conditions(model_thresholds: dict[str, float]) -> list[dict]:
    if set(model_thresholds) != {"M1", "M2", "M3", "M4"}:
        raise ValueError("four_model_thresholds_required")
    rows = [{"method": "Baseline-A", "threshold": "selected", "postprocess": False},
            {"method": "Baseline-B", "threshold": "selected", "postprocess": True}]
    for mode, threshold in (("primary", 0.50), ("sensitivity", None)):
        for model in ("M1", "M2", "M3", "M4"):
            tau = model_thresholds[model] if threshold is None else threshold
            duplicate = mode == "sensitivity" and float(tau) == 0.50
            rows.extend(({"method": model, "threshold": tau, "postprocess": False, "mode": mode,
                          "duplicate_of": f"{model}:primary" if duplicate else None},
                         {"method": model, "threshold": tau, "postprocess": True, "mode": mode,
                          "duplicate_of": f"{model}:primary_pp" if duplicate else None}))
    return rows


def _save_npz(path: Path, **arrays) -> None:
    atomic_npz(path, **arrays)


def prepare_session_features(row: dict, *, data_root: Path, session_out: Path, cfg: dict,
                             manifest_hash: str, config_hash: str, code_hash: str) -> dict:
    data_path = safe_session_path(data_root, row["path_rel"])
    source_files = {name: sha256_file(data_path / name) for name in ("depth_frames.npy", "K.npy", "labels_gt.npy", "meta.json")}
    arrays = load_session_arrays(data_path)
    frames = arrays["depth_frames"]
    K = np.asarray(arrays["K"], dtype=np.float64)
    labels = np.asarray(arrays["labels"])
    gt = labels.astype(bool)
    meta = read_metadata(data_path)
    if K.shape != (3, 3) or not np.isfinite(K).all() or K[0, 0] <= 0 or K[1, 1] <= 0:
        raise ValueError(f"{row['session_id']}: invalid_intrinsics")
    if labels.ndim != 2 or labels.shape != frames.shape[1:] or not np.isfinite(labels).all() or not np.isin(labels, (0, 1)).all():
        raise ValueError(f"{row['session_id']}: labels_must_be_finite_binary_and_on_depth_grid")
    intrinsics_fields = ("fx", "fy", "cx", "cy")
    if all(meta.get(k) is not None for k in intrinsics_fields):
        meta_K = np.asarray([meta["fx"], meta["fy"], meta["cx"], meta["cy"]], dtype=np.float64)
        data_K = np.asarray([K[0, 0], K[1, 1], K[0, 2], K[1, 2]], dtype=np.float64)
        if not np.isfinite(meta_K).all() or not np.allclose(meta_K, data_K, rtol=1e-5, atol=1e-4):
            raise ValueError(f"{row['session_id']}: intrinsics_metadata_mismatch")
    stats = stack_statistics(frames, unit=row["depth_unit"], row_block=int(cfg["resources"]["row_block"]))
    depth_m = stats["median_mm"] / np.float32(1000.0)
    sigma = stats["sigma_z_mm"]
    pilot_params = cfg["features"].get("pilot_vdepth")
    vdepth_params = cfg["features"].get("main_vdepth") if cfg["profile"] == "main_pending" else pilot_params
    if not vdepth_params or not main_parameters_ready(cfg):
        raise ValueError("Vdepth parameters are not frozen for this profile")
    vdepth_info = build_vdepth(stats["median_mm"], params=vdepth_params)
    if not vdepth_info["ok"]:
        raise ValueError(f"{row['session_id']}: {vdepth_info['reason']}")
    grid = depth_to_xyz(depth_m, K)
    valid = np.isfinite(depth_m) & (depth_m > 0) & np.all(np.isfinite(grid), axis=-1)
    combos = candidates(cfg)
    plane_cache: dict[tuple[int, int], dict] = {}
    candidate_maps: dict[str, dict] = {}
    geometry_masks: list[np.ndarray] = []
    plane_logs: dict[str, dict] = {}
    candidate_status: dict[str, dict] = {}
    for c in combos:
        pkey = (int(c["voxel_mm"]), int(c["ransac_inlier_mm"]))
        name = candidate_name(c)
        try:
            if pkey not in plane_cache:
                plane_cache[pkey] = fit_plane_aplus(
                    grid, valid, box_xyxy=cfg["plane"]["center_box_xyxy_1280x720"],
                    ransac_iters=cfg["plane"]["ransac_iters"], inlier_mm=pkey[1], seed=int(cfg["seed"]),
                    voxel_mm=pkey[0], sor_k=cfg["plane"]["sor_k"], sor_std_mul=cfg["plane"]["sor_std_mul"],
                    refit_passes=cfg["plane"]["refit_passes"], refit_residual_mm=cfg["plane"]["refit_residual_mm"],
                    min_points=cfg["plane"].get("min_points", 200))
            plane = plane_cache[pkey]
            plane_logs[name] = plane
            c14 = c14_plane_status(plane, cfg["plane"].get("c14_limits"))
            if not plane.get("ok"):
                candidate_status[name] = {"status": "failed", "failure_scope": "candidate_specific",
                                          "stage": "plane", "reason": plane.get("reason"), "c14": c14}
                continue
            loc = compute_local_features(grid, valid, plane["plane_n"], plane["plane_d"],
                                         window_px=int(c["window_px"]),
                                         min_valid_points_abs=int(cfg["features"]["min_valid_points_abs"]))
            if not np.asarray(loc["geom_valid"], dtype=bool).any():
                candidate_status[name] = {"status": "failed", "failure_scope": "candidate_specific",
                                          "stage": "local_geometry", "reason": "geometry_domain_empty"}
                continue
            geometry_masks.append(loc["geom_valid"])
            candidate_maps[name] = loc
            candidate_status[name] = {"status": "ok", "reason": None, "c14": c14}
        except Exception as exc:
            candidate_status[name] = {"status": "failed", "failure_scope": "unclassified",
                                      "stage": "candidate_processing",
                                      "reason": f"{type(exc).__name__}:{exc}"}
    veval = build_veval(vdepth_info["mask"], geometry_masks)
    if not geometry_masks or not veval.any():
        raise ValueError(f"{row['session_id']}: veval_empty_all_candidates")
    veval_idx = np.flatnonzero(veval)
    y = gt.ravel()[veval_idx].astype(np.uint8)
    coverage = coverage_report(gt, vdepth_info["mask"], veval)
    session_out.mkdir(parents=True, exist_ok=True)
    shared_meta = {"session_id": row["session_id"], "group_unit": cfg["sampling"].get("group_by"),
                   "identity_contract_version": MANIFEST_IDENTITY_VERSION,
                   "manifest_fingerprint": manifest_hash, "config_fingerprint": config_hash,
                   "code_fingerprint": code_hash,
                   "source_sha256": source_files, "feature_version": FEATURES_VERSION, "frames_actual": int(frames.shape[0]),
                   "depth_unit_input": row["depth_unit"], "output_units": {"h": "mm", "R": "mm", "theta": "degree", "sigma_z": "mm"},
                   "sigma_support_min": stats["support_min"], "sigma_ddof": 0, "vdepth_params": vdepth_params,
                   "n_vdepth": int(vdepth_info["mask"].sum()), "n_veval": int(veval_idx.size),
                   "candidate_status": candidate_status,
                   "c14_status": {name: item.get("c14") for name, item in candidate_status.items()},
                   "coverage": coverage, "plane_by_candidate": plane_logs,
                   "drift": drift_metrics_mm(frames, unit=row["depth_unit"], roi_xyxy=cfg["plane"]["center_box_xyxy_1280x720"])}
    _save_npz(session_out / "shared.npz", y=y, veval_idx=veval_idx.astype(np.int32), veval=veval.astype(np.uint8))
    for c in combos:
        name = candidate_name(c)
        if candidate_status[name]["status"] != "ok":
            continue
        loc = candidate_maps[name]
        X = np.column_stack((loc["h_mm"].ravel()[veval_idx], loc["theta_deg"].ravel()[veval_idx],
                             loc["kappa"].ravel()[veval_idx], loc["R_mm"].ravel()[veval_idx],
                             sigma.ravel()[veval_idx])).astype(np.float32)
        if not np.isfinite(X[:, :4]).all():
            raise ValueError(f"{row['session_id']}:{name}:nonfinite_geometry_inside_veval")
        _save_npz(session_out / f"{name}.npz", X=X, h_image_mm=loc["h_mm"].astype(np.float32))
    artifacts = {"shared.npz": sha256_file(session_out / "shared.npz")}
    artifacts.update({f"{candidate_name(c)}.npz": sha256_file(session_out / f"{candidate_name(c)}.npz")
                      for c in combos if candidate_status[candidate_name(c)]["status"] == "ok"})
    shared_meta["artifacts_sha256"] = artifacts
    atomic_write_json(session_out / "meta.json", shared_meta)
    return shared_meta


def _candidate_path(features_root: Path, session_id: str, c: dict) -> Path:
    return features_root / session_id / f"{candidate_name(c)}.npz"


def load_group_data(features_root: Path, sessions: list[str], c: dict) -> tuple[np.ndarray, np.ndarray]:
    xs, ys, baseline_h, veval_masks, point_ids, point_session_index, coverage = [], [], [], [], [], [], []
    for sid in sessions:
        folder = features_root / sid
        meta = json.loads((folder / "meta.json").read_text(encoding="utf-8-sig"))
        with np.load(folder / "shared.npz", allow_pickle=False) as shared:
            y = np.asarray(shared["y"], dtype=np.uint8)
            veval = np.asarray(shared["veval"], dtype=bool)
            idx = np.asarray(shared["veval_idx"], dtype=np.int32)
        with np.load(_candidate_path(features_root, sid, c), allow_pickle=False) as cand:
            x = np.asarray(cand["X"], dtype=np.float32)
            h_image = np.asarray(cand["h_image_mm"], dtype=np.float32)
        if len(x) != len(y):
            raise ValueError(f"cache_mismatch:{sid}:{candidate_name(c)}")
        xs.append(x); ys.append(y); baseline_h.append(h_image); veval_masks.append(veval)
        point_ids.append(idx)
        point_session_index.append(np.full(len(idx), len(point_ids) - 1, dtype=np.uint16))
        coverage.append(meta.get("coverage", {}))
    return {"X": np.concatenate(xs, axis=0), "y": np.concatenate(ys, axis=0),
            "baseline_h": baseline_h, "veval_masks": veval_masks, "veval_idx": np.concatenate(point_ids),
            "point_session_index": np.concatenate(point_session_index), "session_ids": list(sessions), "coverage": coverage}


def _select_rows(X: np.ndarray, y: np.ndarray, model: str, *, train: bool,
                 sigma_median: float | None = None, standardizer: dict | None = None) -> tuple[np.ndarray, dict | None, dict]:
    cols = MODEL_COLS[model]
    data = np.asarray(X[:, cols], dtype=np.float64).copy()
    stats = {"imputed": 0, "n": int(len(data)), "sigma_median_mm": None, "standardizer": None}
    if 4 in cols:
        if train:
            impute = impute_sigma_train(data[:, cols.index(4)])
            sigma_median = impute["median_mm"]
            stats.update({"imputed": impute["n_missing"], "sigma_median_mm": sigma_median})
        missing = int(np.isnan(data[:, cols.index(4)]).sum())
        data[:, cols.index(4)] = impute_sigma_apply(data[:, cols.index(4)], float(sigma_median))
        if not train:
            stats["imputed"] = missing
            stats["sigma_median_mm"] = sigma_median
    if train:
        standardizer = standardize_fit(data)
        stats["standardizer"] = standardizer
    return standardize_apply(data, standardizer), standardizer, stats


def _fit_eval_model(train_parts: list[tuple], val_X: np.ndarray, val_y: np.ndarray,
                    model_name: str, *, max_points: int, alpha: float, seed: int,
                    deps: "PipelineDependencies", permit: ExecutionPermit | None) -> tuple[dict, dict, dict]:
    sampled_x, sampled_y, hashes, sample_indices = [], [], {}, {}
    for part in train_parts:
        X, y, gid = part[:3]
        scene_type = part[3] if len(part) > 3 else None
        sampled = deps.sample(y, max_points=max_points, seed=seed, group_id=gid,
                              **({"scene_type": scene_type} if scene_type else {}))
        idx = np.asarray(sampled["idx"], dtype=np.int64)
        if not len(idx):
            raise ValueError(f"empty_training_sample:{gid}")
        sampled_x.append(X[idx]); sampled_y.append(y[idx]); hashes[gid] = sampled["hash"]
        sample_indices[gid] = idx.copy()
    raw_train = np.concatenate(sampled_x, axis=0)
    y_train = np.concatenate(sampled_y).astype(np.uint8)
    tx, stat, tr_info = _select_rows(raw_train, y_train, model_name, train=True)
    vx, _, va_info = _select_rows(val_X, val_y, model_name, train=False,
                                  sigma_median=tr_info["sigma_median_mm"], standardizer=stat)
    fitted = deps.fit(tx, y_train, alpha=alpha, permit=permit)
    scores = deps.predict(vx, fitted, permit=permit)
    metrics = deps.score(y_val=val_y, scores=scores)
    return metrics, {"n_train": int(len(y_train)), "sample_hashes": hashes,
                     "sample_indices": sample_indices,
                     "train_imputation": tr_info, "validation_imputation": va_info}, fitted, scores


@dataclass
class PipelineDependencies:
    fetch: Callable
    sample: Callable
    fit: Callable
    predict: Callable
    baseline: Callable
    score: Callable


def production_dependencies(profile: str = "pilot_diagnostic_session") -> PipelineDependencies:
    from .modeling import fit_logistic_irls, predict_proba
    from .metrics import score_binary, average_precision_continuous
    from .baseline import baseline_depth_raw
    def fetch(group_data, candidate):
        return group_data(candidate)
    def sample(y, *, max_points, seed, group_id, scene_type=None):
        m = np.ones(len(y), dtype=bool)
        out = (main_train_sample_indices(m, y, scene_type=scene_type, seed=seed, max_n=max_points)
               if profile == "main_pending" and scene_type else
               stratified_sample_indices(m, y, max_n=max_points))
        out["hash"] = indices_hash(out["idx"])
        return out
    def fit(X, y, *, alpha, permit):
        return fit_logistic_irls(X, y, alpha=alpha, permit=permit)
    def predict(X, model, *, permit):
        return predict_proba(X, model, permit=permit)
    def baseline(h_mm, veval_mask, threshold_mm):
        depth = h_mm / 1000.0
        if profile == "main_pending":
            return baseline_depth_raw(depth, veval_mask, threshold_mm)
        return baseline_depth_mask(depth, veval_mask, threshold_mm)
    def score(*, y_val, scores):
        y = np.asarray(y_val, dtype=bool)
        s = np.asarray(scores, dtype=np.float64)
        pred = s >= 0.5
        metrics = score_binary(pred, y, np.ones(y.shape, dtype=bool))
        metrics["ap"] = average_precision_continuous(s, y, np.ones(y.shape, dtype=bool))
        return metrics
    return PipelineDependencies(fetch, sample, fit, predict, baseline, score)


def run_outer_fold_controller(*, groups: dict[str, list[str]], test_group: str, config: dict,
                              group_data: Callable[[str, dict], tuple[np.ndarray, np.ndarray]],
                              output_dir: Path, deps: PipelineDependencies,
                              permit: ExecutionPermit | None, selection_approved: bool) -> dict:
    """Same production fold controller used by the runner; dependencies are injectable for no-fit tests."""
    total_started = time.perf_counter()
    if not selection_approved:
        raise ValueError("candidate_selection_rule_and_tiebreak_require_explicit_approval")
    if test_group not in groups or len(groups) < 3:
        raise ValueError("unknown_test_group_or_insufficient_groups")
    group_ids = sorted(groups)
    outer_train = [g for g in group_ids if g != test_group]
    if test_group in outer_train:
        raise AssertionError("outer_leakage")
    inner = [{"val": vg, "train": [g for g in outer_train if g != vg]} for vg in outer_train]
    if any(not split["train"] or test_group in split["train"] or split["val"] == test_group for split in inner):
        raise AssertionError("invalid_inner_split")
    candidates_list = config["candidate_list"]
    if len(candidates_list) != 18:
        raise ValueError(f"expected_18_candidates_got_{len(candidates_list)}")
    cache: dict[tuple[str, str], dict] = {}
    def fetch(gid, candidate):
        key = (gid, candidate_name(candidate))
        if key not in cache:
            loaded = group_data(gid, candidate)
            if isinstance(loaded, dict):
                cache[key] = loaded
            else:
                cache[key] = {"X": loaded[0], "y": loaded[1], "baseline_h": None, "veval_masks": None}
        return cache[key]

    def baseline_for(data, threshold):
        if data["baseline_h"] is None:
            return deps.baseline(data["X"][:, 0], np.ones(len(data["y"]), dtype=bool), threshold)
        pred = []
        for h_image, vmask in zip(data["baseline_h"], data["veval_masks"]):
            full = deps.baseline(h_image, vmask, threshold)
            pred.append(np.asarray(full, dtype=bool)[vmask])
        return np.concatenate(pred) if pred else np.zeros(0, dtype=bool)
    candidate_rows = []
    inner_details = {}
    selection_started = time.perf_counter()
    for c in candidates_list:
        per_validation = []
        failed = []
        for split in inner:
            try:
                train_parts = [(fetch(g, c)["X"], fetch(g, c)["y"], g) for g in split["train"]]
                val_data = fetch(split["val"], c)
                val_X, val_y = val_data["X"], val_data["y"]
                model_ious = {}
                for model_name in ("M1", "M2", "M3", "M4"):
                    met, _, _, _ = _fit_eval_model(train_parts, val_X, val_y, model_name,
                                                max_points=config["max_points"], alpha=0.01,
                                                seed=int(config["seed"]), deps=deps, permit=permit)
                    model_ious[model_name] = float(met["iou"])
                if any(not np.isfinite(v) for v in model_ious.values()):
                    raise ValueError("undefined_inner_iou")
                per_validation.append({"group": split["val"], "model_iou": model_ious})
            except Exception as exc:
                failed.append({"validation_group": split["val"], "reason": f"{type(exc).__name__}:{exc}"})
        score = float(np.mean([v for row in per_validation for v in row["model_iou"].values()])) if not failed and per_validation else float("-inf")
        candidate_rows.append({"candidate": c, "score": score, "failed": failed, "n_scored_group_model": len(per_validation) * 4})
        inner_details[candidate_name(c)] = per_validation
    eligible = [r for r in candidate_rows if np.isfinite(r["score"]) and not r["failed"]]
    if len(eligible) != len(candidates_list):
        raise RuntimeError("candidate_selection_blocked_due_to_failed_inner_cells; no candidate is favored by fewer failures")
    best_score = max(r["score"] for r in eligible)
    tied = [r for r in eligible if r["score"] == best_score]
    tied.sort(key=lambda r: (r["candidate"]["window_px"], r["candidate"]["voxel_mm"], r["candidate"]["ransac_inlier_mm"]))
    selected = tied[0]["candidate"]
    selection_seconds = time.perf_counter() - selection_started
    baseline_started = time.perf_counter()
    baseline_rows = []
    for threshold in config["baseline_thresholds"]:
        vals = []
        for split in inner:
            val_data = fetch(split["val"], selected)
            val_y = val_data["y"]
            pred = baseline_for(val_data, threshold)
            vals.append(float(deps.score(y_val=val_y, scores=pred.astype(np.float64))["iou"]))
        baseline_rows.append({"threshold_mm": threshold, "mean_iou": float(np.mean(vals))})
    bscore = max(r["mean_iou"] for r in baseline_rows)
    btied = [r["threshold_mm"] for r in baseline_rows if r["mean_iou"] == bscore]
    baseline_threshold = min(btied, key=lambda x: (abs(x - 5), x))
    baseline_seconds = time.perf_counter() - baseline_started
    outer_started = time.perf_counter()
    train_parts = [(fetch(g, selected)["X"], fetch(g, selected)["y"], g) for g in outer_train]
    test_data = fetch(test_group, selected)
    test_X, test_y = test_data["X"], test_data["y"]
    predictions = {}
    metrics_out = {}
    imputation = {}
    sample_hashes = {}
    sample_indices_by_model = {}
    for model_name in ("M1", "M2", "M3", "M4"):
        met, prep, fitted, scores = _fit_eval_model(train_parts, test_X, test_y, model_name,
                                            max_points=config["max_points"], alpha=0.01,
                                            seed=int(config["seed"]), deps=deps, permit=permit)
        predictions[model_name] = np.asarray(scores, dtype=np.float32)
        pred_mask = predictions[model_name] >= 0.5
        h_eval = test_X[:, 0].astype(np.float64)
        gt_mask = np.asarray(test_y, dtype=bool)
        h_pred = float(np.max(h_eval[pred_mask])) if pred_mask.any() else None
        h_acuan = float(np.max(h_eval[gt_mask])) if gt_mask.any() else None
        met["depth"] = {"H_pred_mm": h_pred, "H_acuan_mm": h_acuan,
                        "delta_mask_mm": (h_pred - h_acuan) if h_pred is not None and h_acuan is not None else None,
                        "unit": "mm", "physical_reference": None}
        metrics_out[model_name] = met
        imputation[model_name] = prep
        sample_hashes[model_name] = prep["sample_hashes"]
        sample_indices_by_model[model_name] = prep["sample_indices"]
    canonical_indices = sample_indices_by_model["M1"]
    for model_name in ("M2", "M3", "M4"):
        if set(sample_indices_by_model[model_name]) != set(canonical_indices) or any(
                not np.array_equal(sample_indices_by_model[model_name][gid], canonical_indices[gid])
                for gid in canonical_indices):
            raise RuntimeError("model_training_sample_indices_not_shared")
    base_pred = baseline_for(test_data, baseline_threshold)
    metrics_out["baseline"] = deps.score(y_val=test_y, scores=np.asarray(base_pred, dtype=np.float64))
    metrics_out["baseline"].pop("ap", None)
    h_eval = test_X[:, 0].astype(np.float64)
    gt_mask = np.asarray(test_y, dtype=bool)
    base_mask = np.asarray(base_pred, dtype=bool)
    h_pred = float(np.max(h_eval[base_mask])) if base_mask.any() else None
    h_acuan = float(np.max(h_eval[gt_mask])) if gt_mask.any() else None
    metrics_out["baseline"]["depth"] = {"H_pred_mm": h_pred, "H_acuan_mm": h_acuan,
                                          "delta_mask_mm": (h_pred - h_acuan) if h_pred is not None and h_acuan is not None else None,
                                          "unit": "mm", "physical_reference": None}
    outer_seconds = time.perf_counter() - outer_started
    output_dir.mkdir(parents=True, exist_ok=True)
    point_meta = {key: test_data[key] for key in ("veval_idx", "point_session_index", "session_ids") if key in test_data}
    sample_key_map = {gid: "sample_idx_" + hashlib.sha256(gid.encode("utf-8")).hexdigest()[:16]
                      for gid in canonical_indices}
    sample_arrays = {sample_key_map[gid]: canonical_indices[gid].astype(np.int64)
                     for gid in canonical_indices}
    atomic_npz(output_dir / "predictions.npz", y=test_y.astype(np.uint8), **{f"prob_{k}": v for k, v in predictions.items()},
               baseline_pred=np.asarray(base_pred, dtype=np.uint8), **point_meta, **sample_arrays)
    record = {"group_id": test_group, "group_unit": config["group_unit"], "state": "done",
              "outer_train_groups": outer_train, "selected_candidate": selected, "selection_score": best_score,
              "candidate_scores": candidate_rows, "inner_validation": inner_details,
              "baseline_threshold_mm": baseline_threshold, "baseline_inner_scores": baseline_rows,
              "metrics": metrics_out, "imputation": imputation, "sample_hashes": sample_hashes,
              "sample_index_keys": sample_key_map,
              "coverage": test_data.get("coverage"), "unit_metadata": {"h": "mm", "R": "mm", "sigma_z": "mm", "theta": "degree"},
              "timing_seconds": {"inner_selection": selection_seconds, "baseline_tuning": baseline_seconds,
                                  "outer_refit_and_evaluation": outer_seconds,
                                  "total": time.perf_counter() - total_started},
              "peak_rss_mb": peak_rss_mb(),
              "n_eval": int(len(test_y)), "n_positive": int(np.sum(test_y)),
              "predictions_file": "predictions.npz"}
    return record


class CandidateSpecificFailure(RuntimeError):
    """Feature cache records a verified failure limited to one geometry candidate."""


def _main_training_samples(train_rows: list[dict], data_by_session: dict[str, dict], *,
                           max_points: int, seed: int, deps: PipelineDependencies) -> dict:
    xs, ys, hashes, indices = [], [], {}, {}
    for row in sorted(train_rows, key=lambda item: item["session_id"]):
        sid = row["session_id"]
        data = data_by_session[sid]
        sampled = deps.sample(data["y"], max_points=max_points, seed=seed, group_id=sid,
                              scene_type=row["scene_type"])
        idx = np.asarray(sampled["idx"], dtype=np.int64)
        if idx.size == 0:
            raise ValueError(f"empty_training_sample:{sid}")
        xs.append(np.asarray(data["X"], dtype=np.float32)[idx])
        ys.append(np.asarray(data["y"], dtype=np.uint8)[idx])
        hashes[sid] = sampled.get("hash", indices_hash(idx))
        indices[sid] = idx
    X = np.concatenate(xs, axis=0)
    y = np.concatenate(ys).astype(np.uint8)
    if set(np.unique(y)) != {0, 1}:
        raise ValueError("main_training_sample_missing_class")
    return {"X": X, "y": y, "hashes": hashes, "indices": indices}


def _main_fit_models(samples: dict, *, alpha: float, deps: PipelineDependencies,
                     permit: ExecutionPermit | None) -> dict[str, dict]:
    fitted = {}
    for name in ("M1", "M2", "M3", "M4"):
        X, standardizer, prep = _select_rows(samples["X"], samples["y"], name, train=True)
        model = deps.fit(X, samples["y"], alpha=alpha, permit=permit)
        fitted[name] = {"model": model, "standardizer": standardizer,
                        "train_imputation": prep}
    return fitted


def _main_predict(model_info: dict, data: dict, name: str, *,
                  deps: PipelineDependencies, permit: ExecutionPermit | None) -> np.ndarray:
    X, _, _ = _select_rows(np.asarray(data["X"], dtype=np.float32), data["y"], name,
                           train=False,
                           sigma_median=model_info["train_imputation"]["sigma_median_mm"],
                           standardizer=model_info["standardizer"])
    return np.asarray(deps.predict(X, model_info["model"], permit=permit), dtype=np.float64)


def _positive_hole_key(row: dict) -> str:
    key = str(row.get("hole_id") or "").strip()
    if not key:
        raise ValueError(f"positive_hole_id_missing:{row.get('session_id')}")
    return key


def _main_full_truth(data: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    if len(data.get("veval_masks", [])) != 1 or len(data.get("baseline_h", [])) != 1:
        raise ValueError("main_scene_data_must_contain_one_session")
    veval = np.asarray(data["veval_masks"][0], dtype=bool)
    indices = np.asarray(data["veval_idx"], dtype=np.int64)
    y = np.asarray(data["y"], dtype=bool)
    if indices.shape != y.shape or int(veval.sum()) != len(y):
        raise ValueError("main_scene_data_domain_mismatch")
    full_y = np.zeros(veval.shape, dtype=bool)
    full_y.ravel()[indices] = y
    return full_y, veval, indices


def _main_scene_iou(pred: np.ndarray, y: np.ndarray) -> float:
    return float(score_binary(np.asarray(pred, dtype=bool), np.asarray(y, dtype=bool),
                              np.ones(np.asarray(y).shape, dtype=bool))["iou"])


def run_main_five_fold_experiment(*, rows: list[dict], config: dict,
                                  feature_loader: Callable[[dict, dict], dict],
                                  test_feature_loader: Callable[[dict, dict], dict],
                                  output_dir: Path, deps: PipelineDependencies,
                                  permit: ExecutionPermit | None) -> dict:
    """v28 5-fold development selection, refit on development, one held-out test evaluation."""
    from .reporting import build_model_bundle, FEATURE_ORDERS
    from .splits import stratified_group_folds

    if config.get("profile") != "main_pending" or not main_parameters_ready(config):
        raise PermissionError("main_experiment_prerequisites_not_approved")
    dev = [r for r in rows if r.get("role") == "main" and r.get("split") == "development"]
    test = [r for r in rows if r.get("role") == "main" and r.get("split") == "test"]
    if not dev or not test:
        raise ValueError("main_development_and_test_rows_required")
    folds = stratified_group_folds(rows, seed=int(config["seed"]), n_splits=5)
    by_scene = {str(row["scene_id"]): row for row in dev}
    if len(by_scene) != len(dev):
        raise ValueError("main_duplicate_development_scene_id")
    candidates_list = candidates(config)
    if len(candidates_list) != 18:
        raise ValueError("main_expected_18_geometry_candidates")
    output_dir = Path(output_dir)
    if any((output_dir / name).exists() for name in
           ("main_results.json", "model_bundle.json", "predictions", "training_sample_indices.npz")):
        raise FileExistsError("main_outputs_exist_refusing_overwrite")

    candidate_rows = []
    for candidate in candidates_list:
        positive_scores: dict[str, dict[str, float]] = {}
        positive_attempts = []
        negative_fpr = {}
        failure = None
        for fold in folds:
            train_rows = [by_scene[sid] for sid in fold["train_scene_ids"]]
            val_rows = [by_scene[sid] for sid in fold["validation_scene_ids"]]
            try:
                train_data = {r["session_id"]: feature_loader(r, candidate) for r in train_rows}
                val_data = {r["session_id"]: feature_loader(r, candidate) for r in val_rows}
                samples = _main_training_samples(train_rows, train_data,
                    max_points=int(config["sampling"]["max_points_per_hole"]),
                    seed=int(config["seed"]), deps=deps)
                models = _main_fit_models(samples, alpha=float(config["logistic"]["l2_lambda"]),
                                          deps=deps, permit=permit)
                for row in val_rows:
                    data = val_data[row["session_id"]]
                    y = np.asarray(data["y"], dtype=bool)
                    if row["scene_type"] == "positive":
                        key = _positive_hole_key(row)
                        if not y.any():
                            positive_attempts.append({"scene_id": row["scene_id"], "hole_id": key,
                                "status": "not_evaluable", "reason": "no_positive_ground_truth_in_Veval"})
                            continue
                        scores = {name: _main_scene_iou(_main_predict(models[name], data, name,
                                    deps=deps, permit=permit) >= 0.5, y)
                                  for name in ("M1", "M2", "M3", "M4")}
                        positive_scores[key] = scores
                        positive_attempts.append({"scene_id": row["scene_id"], "hole_id": key,
                                                  "status": "scored", "reason": None})
                    else:
                        sid = str(row["scene_id"])
                        if not len(y):
                            negative_fpr[sid] = {"status": "not_evaluable", "reason": "empty_Veval",
                                                 "models": {name: None for name in MODEL_COLS}}
                            continue
                        if y.any():
                            raise ValueError(f"confirmed_negative_has_positive_label:{sid}")
                        fprs = {name: float(np.mean(_main_predict(models[name], data, name,
                                    deps=deps, permit=permit) >= 0.5)) for name in MODEL_COLS}
                        negative_fpr[sid] = {"status": "scored", "reason": None, "models": fprs}
            except CandidateSpecificFailure as exc:
                failure = {"failure": True, "failure_scope": "candidate_specific", "reason": str(exc)}
                break
            except Exception as exc:
                failure = {"failure": True, "failure_scope": "unclassified",
                           "reason": f"{type(exc).__name__}:{exc}"}
                break
        fpr_summary = {name: {"n": sum(item["status"] == "scored" for item in negative_fpr.values()),
                              "mean": (float(np.mean([item["models"][name] for item in negative_fpr.values()
                                                      if item["status"] == "scored"]))
                                       if any(item["status"] == "scored" for item in negative_fpr.values()) else None)}
                       for name in MODEL_COLS}
        candidate_rows.append({"candidate": candidate, "positive_scene_scores": positive_scores,
                               "positive_attempts": positive_attempts, "negative_fpr_by_scene": negative_fpr,
                               "negative_fpr_summary": fpr_summary, **(failure or {})})
    selection = select_main_geometry(candidate_rows)
    selected = selection["candidate"]

    # Re-run only the selected geometry on the fixed development folds for threshold selection.
    baseline_scores = {t: {} for t in MAIN_BASELINE_THRESHOLDS_MM}
    model_scores = {name: {t: {} for t in MAIN_MODEL_THRESHOLDS} for name in MODEL_COLS}
    baseline_fpr = {t: {} for t in MAIN_BASELINE_THRESHOLDS_MM}
    model_fpr = {name: {t: {} for t in MAIN_MODEL_THRESHOLDS} for name in MODEL_COLS}
    fold_sample_indices = {}
    eligible_holes = set(selection["n_positive_scenes"] and
                         next(row["positive_scene_scores"].keys() for row in candidate_rows
                              if row.get("candidate") == selected and not row.get("failure")) or [])
    for fold in folds:
        train_rows = [by_scene[sid] for sid in fold["train_scene_ids"]]
        val_rows = [by_scene[sid] for sid in fold["validation_scene_ids"]]
        train_data = {r["session_id"]: feature_loader(r, selected) for r in train_rows}
        val_data = {r["session_id"]: feature_loader(r, selected) for r in val_rows}
        samples = _main_training_samples(train_rows, train_data,
            max_points=int(config["sampling"]["max_points_per_hole"]),
            seed=int(config["seed"]), deps=deps)
        models = _main_fit_models(samples, alpha=float(config["logistic"]["l2_lambda"]),
                                  deps=deps, permit=permit)
        fold_sample_indices[str(fold["fold"])] = samples["indices"]
        for row in val_rows:
            data = val_data[row["session_id"]]
            y = np.asarray(data["y"], dtype=bool)
            if row["scene_type"] == "positive":
                key = _positive_hole_key(row)
                if key not in eligible_holes:
                    continue
                h = np.asarray(data["X"][:, 0], dtype=np.float64)
                for threshold in MAIN_BASELINE_THRESHOLDS_MM:
                    baseline_scores[threshold][key] = _main_scene_iou(h > threshold, y)
                for name in MODEL_COLS:
                    probabilities = _main_predict(models[name], data, name, deps=deps, permit=permit)
                    for threshold in MAIN_MODEL_THRESHOLDS:
                        model_scores[name][threshold][key] = _main_scene_iou(probabilities >= threshold / 100.0, y)
            else:
                sid = str(row["scene_id"])
                h = np.asarray(data["X"][:, 0], dtype=np.float64)
                for threshold in MAIN_BASELINE_THRESHOLDS_MM:
                    baseline_fpr[threshold][sid] = float(np.mean(h > threshold)) if len(h) else float("nan")
                for name in MODEL_COLS:
                    probabilities = _main_predict(models[name], data, name, deps=deps, permit=permit)
                    for threshold in MAIN_MODEL_THRESHOLDS:
                        model_fpr[name][threshold][sid] = float(np.mean(probabilities >= threshold / 100.0)) if len(probabilities) else float("nan")
    baseline_selection = select_main_baseline_threshold(baseline_scores)
    model_selections = {name: select_main_model_threshold(model_scores[name]) for name in MODEL_COLS}
    selected_thresholds = {name: model_selections[name]["threshold"] for name in MODEL_COLS}

    # Refit once on all 70 development records; this occurs before the test loader is called.
    dev_data = {r["session_id"]: feature_loader(r, selected) for r in dev}
    final_samples = _main_training_samples(dev, dev_data,
        max_points=int(config["sampling"]["max_points_per_hole"]),
        seed=int(config["seed"]), deps=deps)
    final_models = _main_fit_models(final_samples, alpha=float(config["logistic"]["l2_lambda"]),
                                    deps=deps, permit=permit)
    exported_models = {}
    for name, info in final_models.items():
        weights = np.asarray(info["model"]["weights"], dtype=np.float64)
        exported_models[name] = {"feature_order": FEATURE_ORDERS[name],
                                 "mean": list(info["standardizer"]["mean"]),
                                 "scale": list(info["standardizer"]["scale"]),
                                 "weights": weights[1:].tolist(), "intercept": float(weights[0]),
                                 "imputation_sigma_z_mm": info["train_imputation"]["sigma_median_mm"]
                                 if name in {"M3", "M4"} else None}
    bundle = build_model_bundle(
        run_id=str(config["run_id"]), software_versions={"python": __import__("sys").version.split()[0],
            "numpy": np.__version__}, geometry={"selected_candidate": selected, "plane": config["plane"]},
        preprocessing={"vdepth": config["features"]["main_vdepth"], "domain": "shared_Veval",
            "sigma_support_rule": config["features"]["sigma_support_rule"], "sigma_ddof": 0,
            "sampling": config["sampling"]},
        postprocessing={"connectivity": 8, "operation": "largest_component_then_fill_holes_then_Veval"},
        baseline_threshold_mm=int(baseline_selection["threshold"]),
        sensitivity_thresholds=selected_thresholds, models=exported_models)

    # Held-out test records are first opened after geometry, thresholds, and final models are fixed.
    from .baseline import baseline_depth_raw
    conditions = main_output_conditions(selected_thresholds)
    condition_rows = {f"C{i:02d}": dict(condition) for i, condition in enumerate(conditions, start=1)}
    condition_metrics = {key: [] for key in condition_rows}
    test_failures = []
    test_predictions_dir = output_dir / "predictions"
    test_predictions_dir.mkdir(parents=True, exist_ok=False)
    for row in test:
        try:
            data = test_feature_loader(row, selected)
        except Exception as exc:
            failure = {"session_id": row["session_id"], "scene_id": row.get("scene_id"),
                       "hole_id": row.get("hole_id"), "stage": "selected_candidate_test_feature",
                       "reason": f"{type(exc).__name__}:{exc}"}
            test_failures.append(failure)
            for condition_id, condition in condition_rows.items():
                condition_metrics[condition_id].append({"status": "failed", "scene_id": row["scene_id"],
                    "hole_id": row.get("hole_id"), "scene_type": row["scene_type"],
                    "method": condition["method"], "condition_id": condition_id,
                    "failure_reason": failure["reason"]})
            continue
        gt, veval, indices = _main_full_truth(data)
        h_mm = np.asarray(data["baseline_h"][0], dtype=np.float32)
        full_probabilities = {}
        for name in MODEL_COLS:
            probs = _main_predict(final_models[name], data, name, deps=deps, permit=permit)
            full = np.full(veval.shape, np.nan, dtype=np.float32)
            full.ravel()[indices] = probs.astype(np.float32)
            full_probabilities[name] = full
        predictions_npz = {"y": gt.astype(np.uint8), "veval": veval.astype(np.uint8),
                           "veval_idx": indices.astype(np.int32)}
        baseline_selected = baseline_depth_raw(h_mm / 1000.0, veval, baseline_selection["threshold"])
        for name in MODEL_COLS:
            predictions_npz[f"prob_{name}"] = full_probabilities[name][veval].astype(np.float32)
        predictions_npz["baseline_raw"] = baseline_selected.astype(np.uint8)
        model_tau_masks = {}
        for name in MODEL_COLS:
            model_tau_masks[(name, "primary")] = np.isfinite(full_probabilities[name]) & (full_probabilities[name] >= .5) & veval
            model_tau_masks[(name, "sensitivity")] = np.isfinite(full_probabilities[name]) & (
                full_probabilities[name] >= selected_thresholds[name]) & veval
        for index, (condition_id, condition) in enumerate(condition_rows.items(), start=1):
            method = condition["method"]
            postprocess = bool(condition["postprocess"])
            if method.startswith("Baseline"):
                pred = baseline_selected.copy()
                if postprocess:
                    pred = largest_component_pp(pred, veval)
                scores = None
            else:
                mode = condition["mode"]
                pred = model_tau_masks[(method, mode)].copy()
                scores = full_probabilities[method]
                if postprocess:
                    pred = largest_component_pp(pred, veval)
            metric = summarize_h05(pred, gt, veval, scene_type=row["scene_type"], scores=scores)
            metric.update({"scene_id": row["scene_id"], "hole_id": row.get("hole_id"),
                           "method": method, "condition_id": condition_id,
                           "postprocess": postprocess, "threshold": condition["threshold"]})
            if row["scene_type"] == "positive":
                pred_values = h_mm[pred & veval]
                gt_values = h_mm[gt & veval]
                metric["depth_max_mm"] = {"pred": float(np.max(pred_values)) if pred_values.size else None,
                    "acuan": float(np.max(gt_values)) if gt_values.size else None}
            condition_metrics[condition_id].append(metric)
            predictions_npz[f"pred_{index:02d}"] = pred.astype(np.uint8)
        atomic_npz(test_predictions_dir / f"{row['session_id']}.npz", **predictions_npz)

    summaries = {}
    for condition_id, metrics in condition_metrics.items():
        positives = [m for m in metrics if m.get("method") and m.get("hole_id")]
        negatives = [m for m in metrics if m.get("method") and m.get("fpr") is not None]
        summaries[condition_id] = {"condition": condition_rows[condition_id],
            "n_positive_expected": sum(r.get("scene_type") == "positive" for r in test),
            "n_positive_iou": sum(np.isfinite(m.get("iou", np.nan)) for m in positives),
            "macro_iou": float(np.mean([m["iou"] for m in positives if np.isfinite(m.get("iou", np.nan))]))
                         if any(np.isfinite(m.get("iou", np.nan)) for m in positives) else None,
            "n_positive_f1": sum(np.isfinite(m.get("f1", np.nan)) for m in positives),
            "macro_f1": float(np.mean([m["f1"] for m in positives if np.isfinite(m.get("f1", np.nan))]))
                        if any(np.isfinite(m.get("f1", np.nan)) for m in positives) else None,
            "n_negative_fpr": sum(np.isfinite(m.get("fpr", np.nan)) for m in negatives),
            "macro_fpr": float(np.mean([m["fpr"] for m in negatives if np.isfinite(m.get("fpr", np.nan))]))
                         if any(np.isfinite(m.get("fpr", np.nan)) for m in negatives) else None,
            "n_failed_scenes": len({m["scene_id"] for m in metrics if m.get("status") == "failed"}),
            "per_scene": metrics}

    primary_metrics = {}
    for method in ("M1", "M2", "M3", "M4"):
        cid = next(key for key, item in condition_rows.items()
                   if item["method"] == method and item["mode"] == "primary" and not item["postprocess"])
        primary_metrics[method] = {m["hole_id"]: m for m in condition_metrics[cid] if m.get("hole_id")}
    contrasts = {}
    for left, right in (("M2", "M1"), ("M4", "M3"), ("M3", "M1"), ("M4", "M2")):
        for metric_name in ("iou", "f1"):
            deltas = []
            up = down = tie = 0
            by_hole = {}
            common = sorted(set(primary_metrics[left]) & set(primary_metrics[right]))
            for hole in common:
                a = primary_metrics[left][hole].get(metric_name)
                b = primary_metrics[right][hole].get(metric_name)
                if a is None or b is None or not (np.isfinite(a) and np.isfinite(b)):
                    continue
                delta = (float(a) - float(b)) * 100.0
                by_hole[hole] = delta; deltas.append(delta)
                up += delta > 0; down += delta < 0; tie += delta == 0
            contrasts[f"{left}-{right}:{metric_name}"] = {"unit": "percentage_points", "n": len(deltas),
                "mean": float(np.mean(deltas)) if deltas else None,
                "median": float(np.median(deltas)) if deltas else None,
                "improved": int(up), "declined": int(down), "tied": int(tie), "per_hole": by_hole}

    index_path = output_dir / "training_sample_indices.npz"
    index_arrays = {}
    index_map = {}
    for fold_id, by_session in fold_sample_indices.items():
        for sid, idx in by_session.items():
            key = f"f{fold_id}_" + hashlib.sha256(sid.encode("utf-8")).hexdigest()[:16]
            index_arrays[key] = idx.astype(np.int64); index_map[key] = {"fold": fold_id, "session_id": sid}
    for sid, idx in final_samples["indices"].items():
        key = "final_" + hashlib.sha256(sid.encode("utf-8")).hexdigest()[:16]
        index_arrays[key] = idx.astype(np.int64); index_map[key] = {"fit": "all_development", "session_id": sid}
    atomic_npz(index_path, **index_arrays)
    if test_failures:
        bundle["status"] = "test_incomplete"
    atomic_write_json(output_dir / "model_bundle.json", bundle)
    result = {"methodology_version": 28, "profile": "main_pending", "run_id": config["run_id"],
        "fold_plan": folds, "geometry_selection": {**selection, "candidate_rows": candidate_rows},
        "baseline_threshold_selection": baseline_selection, "model_threshold_selections": model_selections,
        "negative_fpr_by_threshold": {"baseline": baseline_fpr, "models": model_fpr},
        "test_condition_summaries": summaries, "rq2_paired_contrasts": contrasts,
        "sampling": {"algorithm": config["sampling"]["algorithm"], "max_points_per_session": 10000,
                     "shared_indices_for_models": True, "index_file": index_path.name,
                     "index_key_map": index_map},
        "artifacts": {"model_bundle": "model_bundle.json", "predictions_dir": "predictions"},
        "test_rows": len(test), "test_failures": test_failures,
        "development_rows": len(dev), "test_contents_read_after_selection": True}
    atomic_write_json(output_dir / "main_results.json", result)
    return result


def production_group_data(features_root: Path, groups: dict[str, list[str]], gid: str, c: dict):
    return load_group_data(features_root, groups[gid], c)


def aggregate_records(records: dict[str, dict], expected_groups: list[str]) -> dict:
    found = sorted(records)
    if found != sorted(expected_groups) or len(found) != len(set(found)):
        raise ValueError("aggregate_requires_each_expected_outer_group_exactly_once")
    model_names = ("M1", "M2", "M3", "M4", "baseline")
    metrics = {}
    for model in model_names:
        metrics[model] = {}
        for key in ("iou", "f1", "precision", "recall", "ap"):
            vals = [records[g]["metrics"][model].get(key, np.nan) for g in found]
            finite = [float(v) for v in vals if v is not None and np.isfinite(float(v))]
            metrics[model][key] = {"mean": float(np.mean(finite)) if finite else None,
                                   "median": float(np.median(finite)) if finite else None, "n": len(finite)}
    contrasts = {}
    for a, b in (("M2", "M1"), ("M4", "M3"), ("M3", "M1"), ("M4", "M2")):
        contrasts[f"{a}-{b}"] = {}
        for key in ("iou", "f1"):
            vals = [100 * (float(records[g]["metrics"][a][key]) - float(records[g]["metrics"][b][key]))
                    for g in found if records[g]["metrics"][a][key] is not None and records[g]["metrics"][b][key] is not None
                    and np.isfinite(float(records[g]["metrics"][a][key])) and np.isfinite(float(records[g]["metrics"][b][key]))]
            contrasts[f"{a}-{b}"][key] = {"mean_pp": float(np.mean(vals)) if vals else None,
                                           "median_pp": float(np.median(vals)) if vals else None,
                                           "up": sum(x > 0 for x in vals), "tie": sum(x == 0 for x in vals),
                                           "down": sum(x < 0 for x in vals), "n": len(vals)}
    return {"state": "complete", "groups": found, "group_count": len(found), "metrics": metrics, "contrasts": contrasts}
