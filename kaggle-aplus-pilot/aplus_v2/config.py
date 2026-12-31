from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

PROFILE_PILOT = "pilot_existing"
PROFILE_PILOT_DIAGNOSTIC = "pilot_diagnostic_session"
PROFILE_E2 = "e2_pretest"
PROFILE_MAIN = "main_pending"
PROFILES = {PROFILE_PILOT, PROFILE_PILOT_DIAGNOSTIC, PROFILE_E2, PROFILE_MAIN}

WINDOWS = [21, 31, 41]
VOXELS_MM = [2, 5]
RANSAC_INLIERS_MM = [3, 5, 7]
BASELINE_THRESHOLDS_MM = [2, 3, 4, 5, 6, 7, 8, 9, 10]
MAIN_BASELINE_THRESHOLDS_MM = list(range(2, 21))
MAIN_MODEL_THRESHOLDS = list(range(20, 71, 2))

REQUIRED_TOP = {
    "profile", "run_id", "seed", "sessions", "paths", "sampling", "features",
    "plane", "logistic", "thresholds", "evaluation", "qc", "resources", "safety",
}
REQUIRED_SAFETY = {"allow_training", "require_explicit_execute", "require_new_or_resumable_run"}
MAIN_PRETEST_APPROVALS = ("vdepth", "frames", "drift", "registration", "active_area", "c14")
MODE_TOKENS = {
    "prepare-features": "I_UNDERSTAND_FEATURE_EXTRACTION",
    "one-fold": "I_UNDERSTAND_ONE_FOLD_TRAINING",
    "resume": "I_UNDERSTAND_RESUME_TRAINING",
    "aggregate": "I_UNDERSTAND_AGGREGATION_ONLY",
    "main-experiment": "I_UNDERSTAND_MAIN_EXPERIMENT",
}


def _product_combos():
    combos = []
    for win in WINDOWS:
        for voxel in VOXELS_MM:
            for rin in RANSAC_INLIERS_MM:
                combos.append({"window_px": win, "voxel_mm": voxel, "ransac_inlier_mm": rin})
    return combos


COMBOS_18 = _product_combos()


def default_config(profile: str = PROFILE_PILOT) -> dict:
    if profile not in PROFILES:
        raise ValueError(f"profile tidak dikenal: {profile}")
    return {
        "profile": profile,
        "run_id": "TBD_RUN_ID",
        "seed": 0,
        "sessions": [],
        "manifest": ("aplus_v2/templates/manifest_e2_template.csv" if profile == PROFILE_E2
                     else "aplus_v2/templates/manifest_template.csv"),
        "paths": {
            "data_root": "../data",
            "scratch_root": "./scratch",
            "output_root": "./output",
            "checkpoint_source": "",
            "feature_cache_source": "",
        },
        "sampling": {
            "max_points_per_hole": 10000,
            "algorithm": "deterministic_proportional_stratified_no_replacement",
            "deterministic": True,
            "group_by": ("road_id" if profile == PROFILE_MAIN else
                         "session_id" if profile == PROFILE_E2 else
                         "session_id_proxy" if profile == PROFILE_PILOT_DIAGNOSTIC else "physical_hole_id"),
        },
        "features": {
            "windows_px": WINDOWS,
            "min_valid_points_abs": 200,
            "sigma_support_min": 3,
            "sigma_support_rule": "max(3, ceil(T/2))",
            "sigma_ddof": 0,
            "sigma_units": "mm",
            "coord_units": "m",
            "depth_valid": "finite_and_positive",
            "impute_sigma": "median_train_fold_only",
            "main_vdepth": None,
            "pilot_vdepth": None if profile == PROFILE_MAIN else {
                "status": "historical_pilot_temporary_not_main_final",
                "margin_l": 250, "margin_r": 200, "margin_t": 0, "margin_b": 0,
                "band_near_m": 0.20, "band_far_m": 0.15,
                "zmed_box_xyxy": [250, 1079, 120, 600],
                "min_depth_m": 0.05, "max_depth_m": 3.0,
                "source": "research-context/DATASET-ACQUISITION.md; config/validity-2026-12-24-pilot.json",
            },
        },
        "plane": {
            "method": "ransac_peripheral_b2",
            "sor_k": 20,
            "sor_std_mul": 2.0,
            "voxel_mm_candidates": VOXELS_MM,
            "ransac_iters": 2000,
            "ransac_inlier_mm_candidates": RANSAC_INLIERS_MM,
            "refit_passes": 2,
            "refit_residual_mm": 5.0,
            "orient_normal_to_camera": True,
            "c14_limits": None,
            "c14_limits_status": "pending_pretest",
            "box_center_excluded_for_initial_candidates_only": True,
            "center_box_xyxy_1280x720": [400, 880, 210, 510],
            "center_box_convention": "x0_x1_y0_y1_inclusive_verified_in_plane.py",
        },
        "logistic": {
            "models": {
                "M1": ["h"],
                "M2": ["h", "theta", "kappa", "R"],
                "M3": ["h", "sigma_z"],
                "M4": ["h", "theta", "kappa", "R", "sigma_z"],
            },
            "a3_mapping_order": ["H0", "D0", "H1", "D1"],
            "loss": "mean_log_loss_plus_l2",
            "l2_lambda": 0.01,
            "penalize_intercept": False,
            "prob_threshold": 0.5,
            "solver": "newton_irls_stable",
            "max_iters": 60,
            "step_atol": 1e-8,
        },
        "thresholds": {
            "baseline_t_hole_mm": MAIN_BASELINE_THRESHOLDS_MM if profile == PROFILE_MAIN else BASELINE_THRESHOLDS_MM,
            "model_sensitivity_hundredths": MAIN_MODEL_THRESHOLDS if profile == PROFILE_MAIN else [],
            "baseline_tie_break": ["closest_to_5mm", "smaller"],
            "baseline_component_connectivity": 8,
            "baseline_fill_holes": True,
        },
        "evaluation": {
            "outer": "stratified_group_5fold_development_only" if profile == PROFILE_MAIN else "nested_leave_one_group_out",
            "inner": "none_five_fold_development_only" if profile == PROFILE_MAIN else "nested_leave_one_group_out_within_outer_train",
            "primary_metric": ("macro_iou_pothole_per_hole" if profile == PROFILE_MAIN else "macro_iou_pothole_per_group"),
            "secondary_metrics": ["f1", "precision", "recall", "ap_continuous_score"],
            "contrasts_pp": {"RQ1": [], "RQ2": ["M2-M1", "M4-M3", "M3-M1", "M4-M2"]},
            "rq1_outputs": ["baseline_and_M1_M4_iou_f1", "confirmed_negative_macro_fpr"],
            "paired_unit": ("hole_id" if profile == PROFILE_MAIN else
                            "session_proxy_group" if profile == PROFILE_PILOT_DIAGNOSTIC else "physical_hole_id"),
            "validation_group": "road_id" if profile == PROFILE_MAIN else "physical_hole_id",
            "sampling_unit": "session_id" if profile == PROFILE_MAIN else "physical_hole_id",
            "domain": "Veval_shared_per_session",
            "vdepth_excludes_gt_and_scores": True,
            "report_near_mm": 2,
            "report_edge_px": 2,
            "candidate_selection_rule": ("v28_11A_equal_positive_scene_then_equal_model_weight_raw_iou_tau_0.50" if profile == PROFILE_MAIN else "PROPOSAL_ONLY_mean_iou_equal_group_and_model_weight_then_deterministic_tiebreak"),
            "candidate_selection_frozen": False,
            "selection_rule_approved": profile == PROFILE_MAIN,
            "candidate_tiebreak_approved": profile == PROFILE_MAIN,
            "model_sensitivity_rule": "v28_D2_raw_macro_positive_iou_tie_nearest_0.50_then_lower" if profile == PROFILE_MAIN else None,
        },
        "qc": {
            "distance_nominal_m": 0.70,
            "distance_tolerance_m": 0.02,
            "distance_tolerance_status": "pending_pretest",
            "fps": 15,
            "b02_frame_prefixes": [5, 10, 15, 20, 27, 30],
            "t_status": "pilot_uses_actual_frames_pending_e2_for_main",
            "drift_metric": "P95_minus_P5_median_depth_center_roi_mm",
            "drift_threshold_mm": 5.0,
            "drift_threshold_status": "pending_e2",
            "validity_coverage_target": 0.95,
            "validity_coverage_status": "pretest_target_not_exclusion_rule",
            "main_pretest_approvals": {key: False for key in MAIN_PRETEST_APPROVALS},
        },
        "resources": {"row_block": 24, "target_peak_mb": 800, "threads": 1, "random_seed_fixed": True},
        "safety": {
            "allow_training": False,
            "require_explicit_execute": True,
            "require_new_or_resumable_run": True,
            "allow_real_data_feature_extraction": False,
            "allow_network": False,
            "dry_run_only_default": True,
            "execute_token_env": "APLUS_CONFIRM_TOKEN",
            "allow_aggregate": False,
        },
        "notes": {
            "pilot_identity_warning": "physical_hole_id pilot belum diverifikasi; LOSO diagnostik saja. Jangan klaim LOHO per lubang fisik.",
            "main_activation_blocked": profile == PROFILE_MAIN,
            "e2_status": "preflight_and_d6_only_no_training" if profile == PROFILE_E2 else "separate_profile_required",
        },
    }


def load_config(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def config_fingerprint(cfg: dict) -> str:
    raw = json.dumps(cfg, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def validate_config(cfg: dict) -> list[str]:
    """Schema/static validation only. NOT execution authorization."""
    errors = []
    for k in sorted(REQUIRED_TOP):
        if k not in cfg:
            errors.append(f"missing:{k}")
    safety = cfg.get("safety", {})
    for k in sorted(REQUIRED_SAFETY):
        if k not in safety:
            errors.append(f"missing:safety.{k}")
    profile = cfg.get("profile")
    if profile not in PROFILES:
        errors.append("invalid:profile")
    if cfg.get("seed") is None:
        errors.append("missing:seed")
    run_id = str(cfg.get("run_id") or "")
    if not run_id:
        errors.append("missing:run_id")
    samp = cfg.get("sampling", {})
    if samp.get("max_points_per_hole") != 10000:
        errors.append("invalid:sampling.max_points_per_hole")
    if not samp.get("deterministic", False):
        errors.append("invalid:sampling.deterministic")
    feat = cfg.get("features", {})
    if feat.get("min_valid_points_abs") != 200:
        errors.append("invalid:features.min_valid_points_abs")
    if feat.get("windows_px") != WINDOWS:
        errors.append("invalid:features.windows_px")
    plane = cfg.get("plane", {})
    if plane.get("refit_passes") != 2 or plane.get("refit_residual_mm") != 5.0:
        errors.append("invalid:plane.refit")
    if plane.get("sor_k") != 20 or plane.get("sor_std_mul") != 2.0:
        errors.append("invalid:plane.sor")
    if plane.get("ransac_iters") != 2000:
        errors.append("invalid:plane.ransac_iters")
    log = cfg.get("logistic", {})
    if log.get("l2_lambda") != 0.01:
        errors.append("invalid:logistic.l2_lambda")
    if log.get("penalize_intercept") is not False:
        errors.append("invalid:logistic.penalize_intercept")
    if log.get("prob_threshold") != 0.5:
        errors.append("invalid:logistic.prob_threshold")
    models = log.get("models", {})
    expected = {"M1": ["h"], "M2": ["h", "theta", "kappa", "R"], "M3": ["h", "sigma_z"], "M4": ["h", "theta", "kappa", "R", "sigma_z"]}
    if models != expected:
        errors.append("invalid:logistic.models")
    thr = cfg.get("thresholds", {})
    expected_baseline = MAIN_BASELINE_THRESHOLDS_MM if profile == PROFILE_MAIN else BASELINE_THRESHOLDS_MM
    if thr.get("baseline_t_hole_mm") != expected_baseline:
        errors.append("invalid:thresholds.baseline_t_hole_mm")
    if profile == PROFILE_MAIN and thr.get("model_sensitivity_hundredths") != MAIN_MODEL_THRESHOLDS:
        errors.append("invalid:thresholds.model_sensitivity_hundredths")
    ev = cfg.get("evaluation", {})
    if ev.get("outer") not in {"nested_leave_one_hole_out", "nested_leave_one_group_out", "stratified_group_5fold_development_only"}:
        errors.append("invalid:evaluation.outer")
    if ev.get("primary_metric") not in {"macro_iou_pothole_per_hole", "macro_iou_pothole_per_group"}:
        errors.append("invalid:evaluation.primary_metric")
    if profile == PROFILE_MAIN:
        expected_contrasts = {"RQ1": [], "RQ2": ["M2-M1", "M4-M3", "M3-M1", "M4-M2"]}
        if ev.get("primary_metric") != "macro_iou_pothole_per_hole":
            errors.append("invalid:main_primary_metric_must_be_per_hole")
        if ev.get("contrasts_pp") != expected_contrasts or ev.get("paired_unit") != "hole_id":
            errors.append("invalid:main_rq_or_paired_unit")
        if ev.get("validation_group") != "road_id" or ev.get("sampling_unit") != "session_id":
            errors.append("invalid:main_group_or_sampling_unit")
        if "t_candidates" in cfg.get("qc", {}) or cfg.get("qc", {}).get("b02_frame_prefixes") != [5, 10, 15, 20, 27, 30]:
            errors.append("invalid:main_b02_prefixes")
    # type checks only; locked-default is policy, not schema
    for k in ("allow_training", "require_explicit_execute", "allow_real_data_feature_extraction"):
        if not isinstance(safety.get(k), bool):
            errors.append(f"invalid:safety.{k}_type")
    if safety.get("allow_network") is not False:
        errors.append("invalid:safety.allow_network_must_be_false")
    if not isinstance(safety.get("allow_aggregate", False), bool):
        errors.append("invalid:safety.allow_aggregate_type")
    run_id = str(cfg.get("run_id") or "")
    if run_id and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}", run_id):
        errors.append("invalid:run_id_characters")
    return errors


def safety_state(cfg: dict) -> dict:
    s = cfg.get("safety", {})
    return {
        "allow_training": bool(s.get("allow_training", False)),
        "require_explicit_execute": bool(s.get("require_explicit_execute", True)),
        "allow_real_data_feature_extraction": bool(s.get("allow_real_data_feature_extraction", False)),
        "dry_run_only_default": bool(s.get("dry_run_only_default", True)),
    }


def main_parameters_ready(cfg: dict) -> bool:
    if cfg.get("profile") != PROFILE_MAIN:
        return True
    approvals = cfg.get("qc", {}).get("main_pretest_approvals", {})
    vdepth = cfg.get("features", {}).get("main_vdepth")
    return (isinstance(vdepth, dict) and bool(vdepth) and
            all(approvals.get(key) is True for key in MAIN_PRETEST_APPROVALS))


def assert_execution_authorized(cfg: dict, *, mode: str, execute: bool, confirm_training: str | None,
                                allow_modes: set[str]) -> None:
    """Per-call authorization. Never grants implicit permission."""
    errs = validate_config(cfg)
    if errs:
        raise PermissionError("config_invalid:" + ",".join(errs))
    if mode not in allow_modes:
        raise PermissionError(f"mode_not_authorized:{mode}")
    if not execute:
        raise PermissionError("execution_blocked:--execute-required")
    if mode not in allow_modes or mode not in MODE_TOKENS:
        raise PermissionError(f"execution_blocked:unsupported_mode:{mode}")
    s = cfg.get("safety", {})
    if mode in {"one-fold", "resume", "main-experiment"} and not s.get("allow_training", False):
        raise PermissionError("execution_blocked:safety.allow_training=false")
    if mode == "prepare-features" and not s.get("allow_real_data_feature_extraction", False):
        raise PermissionError("execution_blocked:safety.allow_real_data_feature_extraction=false")
    if mode == "aggregate" and not s.get("allow_aggregate", False):
        raise PermissionError("execution_blocked:safety.allow_aggregate=false")
    if not s.get("require_explicit_execute", True):
        raise PermissionError("execution_blocked:safety.require_explicit_execute=false")
    expected_token = f"{MODE_TOKENS[mode]}:{cfg.get('profile')}:{cfg.get('run_id')}"
    if confirm_training != expected_token:
        raise PermissionError("execution_blocked:confirm_token_mismatch")
    profile = cfg.get("profile")
    if profile == PROFILE_MAIN and not main_parameters_ready(cfg):
        raise PermissionError("execution_blocked:main_pending_locked")
    if str(cfg.get("run_id") or "") in {"", "TBD_RUN_ID"}:
        raise PermissionError("execution_blocked:run_id_placeholder")


def combos(cfg: dict) -> list[dict]:
    feat = cfg.get("features", {})
    plane = cfg.get("plane", {})
    wins = feat.get("windows_px", WINDOWS)
    vox = plane.get("voxel_mm_candidates", VOXELS_MM)
    rins = plane.get("ransac_inlier_mm_candidates", RANSAC_INLIERS_MM)
    out = []
    for w in wins:
        for v in vox:
            for r in rins:
                out.append({"window_px": w, "voxel_mm": v, "ransac_inlier_mm": r})
    return out


def candidates(cfg: dict) -> list[dict]:
    return combos(cfg)


def plan_summary(cfg: dict, n_groups: int | None = None, group_ids: list[str] | None = None) -> dict:
    c = combos(cfg)
    n = len(c)
    models = list(cfg.get("logistic", {}).get("models", {}).keys())
    thresholds = cfg.get("thresholds", {}).get("baseline_t_hole_mm", [])
    out = {
        "profile": cfg.get("profile"),
        "run_id": cfg.get("run_id"),
        "n_combos": n,
        "combos": c,
        "n_models": len(models),
        "models": models,
        "n_baseline_thresholds": len(thresholds),
        "safety": safety_state(cfg),
        "selection_rule": cfg.get("evaluation", {}).get("candidate_selection_rule"),
        "selection_frozen": bool(cfg.get("evaluation", {}).get("candidate_selection_frozen", False)),
    }
    if group_ids is not None:
        out["group_ids"] = list(group_ids)
        out["n_groups"] = len(group_ids)
        n_groups = len(group_ids)
    elif n_groups is not None:
        out["n_groups"] = n_groups
        out["n_groups_source"] = "manual_hypothetical_not_for_execution"
    else:
        n_groups = None
    if n_groups is not None:
        inner = n_groups * (n_groups - 1) * n * len(models) if n_groups >= 2 else 0
        outer = n_groups * len(models) if n_groups >= 1 else 0
        out["naive_inner_solver_calls"] = inner
        out["outer_refits"] = outer
        out["note"] = "naive count only; one-group authorization never expands to all groups; no duration claim"
    return out
