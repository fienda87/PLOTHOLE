from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import time
from pathlib import Path
from typing import Callable

import numpy as np

from .baseline import baseline_depth_mask
from .cache import hash_dict
from .config import candidates, MAIN_BASELINE_THRESHOLDS_MM, MAIN_MODEL_THRESHOLDS, main_parameters_ready
from .dataio import load_session_arrays, read_metadata, safe_session_path
from .features import build_veval, build_vdepth, compute_local_features, drift_metrics_mm, stack_statistics, coverage_report
from .io_utils import atomic_npz, atomic_write_json, sha256_file
from .manifest import MANIFEST_IDENTITY_VERSION
from .metrics import score_binary, average_precision_continuous, depth_compare_mm
from .modeling import fit_logistic_irls, predict_proba, standardize_fit, standardize_apply, impute_sigma_train, impute_sigma_apply
from .plane import depth_to_xyz, fit_plane_aplus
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


def select_main_baseline_threshold(rows: dict[int, list[float]]) -> dict:
    return _select_threshold(rows, MAIN_BASELINE_THRESHOLDS_MM, target_mm=5)


def select_main_model_threshold(rows: dict[float, list[float]]) -> dict:
    thresholds = [x / 100.0 for x in MAIN_MODEL_THRESHOLDS]
    return _select_threshold(rows, thresholds, target_mm=0.50)


def _select_threshold(rows, thresholds, *, target_mm):
    scored = []
    for threshold in thresholds:
        vals = [float(x) for x in rows.get(threshold, []) if np.isfinite(float(x))]
        if vals:
            scored.append((float(np.mean(vals)), threshold, len(vals)))
    if not scored:
        raise ValueError("no_defined_validation_iou")
    top = max(x[0] for x in scored)
    tied = [x for x in scored if x[0] == top]
    _, threshold, n = min(tied, key=lambda x: (abs(float(x[1]) - target_mm), float(x[1])))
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
            if not plane.get("ok"):
                candidate_status[name] = {"status": "failed", "failure_scope": "candidate_specific",
                                          "stage": "plane", "reason": plane.get("reason")}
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
            candidate_status[name] = {"status": "ok", "reason": None}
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
    sampled_x, sampled_y, hashes = [], [], {}
    for part in train_parts:
        X, y, gid = part[:3]
        scene_type = part[3] if len(part) > 3 else None
        sampled = deps.sample(y, max_points=max_points, seed=seed, group_id=gid,
                              **({"scene_type": scene_type} if scene_type else {}))
        idx = np.asarray(sampled["idx"], dtype=np.int64)
        if not len(idx):
            raise ValueError(f"empty_training_sample:{gid}")
        sampled_x.append(X[idx]); sampled_y.append(y[idx]); hashes[gid] = sampled["hash"]
    raw_train = np.concatenate(sampled_x, axis=0)
    y_train = np.concatenate(sampled_y).astype(np.uint8)
    tx, stat, tr_info = _select_rows(raw_train, y_train, model_name, train=True)
    vx, _, va_info = _select_rows(val_X, val_y, model_name, train=False,
                                  sigma_median=tr_info["sigma_median_mm"], standardizer=stat)
    fitted = deps.fit(tx, y_train, alpha=alpha, permit=permit)
    scores = deps.predict(vx, fitted, permit=permit)
    metrics = deps.score(y_val=val_y, scores=scores)
    return metrics, {"n_train": int(len(y_train)), "sample_hashes": hashes,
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
        return baseline_depth_mask(h_mm / 1000.0, veval_mask, threshold_mm)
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
    atomic_npz(output_dir / "predictions.npz", y=test_y.astype(np.uint8), **{f"prob_{k}": v for k, v in predictions.items()},
               baseline_pred=np.asarray(base_pred, dtype=np.uint8), **point_meta)
    record = {"group_id": test_group, "group_unit": config["group_unit"], "state": "done",
              "outer_train_groups": outer_train, "selected_candidate": selected, "selection_score": best_score,
              "candidate_scores": candidate_rows, "inner_validation": inner_details,
              "baseline_threshold_mm": baseline_threshold, "baseline_inner_scores": baseline_rows,
              "metrics": metrics_out, "imputation": imputation, "sample_hashes": sample_hashes,
              "coverage": test_data.get("coverage"), "unit_metadata": {"h": "mm", "R": "mm", "sigma_z": "mm", "theta": "degree"},
              "timing_seconds": {"inner_selection": selection_seconds, "baseline_tuning": baseline_seconds,
                                  "outer_refit_and_evaluation": outer_seconds,
                                  "total": time.perf_counter() - total_started},
              "peak_rss_mb": peak_rss_mb(),
              "n_eval": int(len(test_y)), "n_positive": int(np.sum(test_y)),
              "predictions_file": "predictions.npz"}
    return record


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
