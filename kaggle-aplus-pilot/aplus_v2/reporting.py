from __future__ import annotations

import math


FEATURE_ORDERS = {"M1": ["h_mm"], "M2": ["h_mm", "theta_deg", "kappa", "R_mm"],
                  "M3": ["h_mm", "sigma_z_mm"],
                  "M4": ["h_mm", "theta_deg", "kappa", "R_mm", "sigma_z_mm"]}


def validate_model_bundle(bundle: dict) -> list[str]:
    errors = []
    if bundle.get("is_example") is not False:
        errors.append("bundle_example_or_marker_missing")
    if bundle.get("status") != "ready":
        errors.append("bundle_not_ready")
    if bundle.get("methodology_version") != 28 or not bundle.get("run_id"):
        errors.append("bundle_identity_missing")
    for field in ("software_versions", "geometry", "preprocessing", "postprocessing"):
        if not isinstance(bundle.get(field), dict) or not bundle[field]:
            errors.append(f"bundle_{field}_missing")
    baseline = bundle.get("baseline", {})
    if baseline.get("threshold_mm") not in range(2, 21) or baseline.get("operator") != ">":
        errors.append("baseline_threshold_or_operator_invalid")
    if bundle.get("main_probability_threshold") != 0.5 or bundle.get("probability_operator") != ">=":
        errors.append("main_probability_rule_invalid")
    models = bundle.get("models", {})
    if set(models) != set(FEATURE_ORDERS):
        errors.append("bundle_models_incomplete")
    for name, order in FEATURE_ORDERS.items():
        model = models.get(name, {})
        if model.get("feature_order") != order:
            errors.append(f"{name}:feature_order_invalid")
            continue
        mean, scale, weights = model.get("mean"), model.get("scale"), model.get("weights")
        if not all(isinstance(x, list) and len(x) == len(order) for x in (mean, scale, weights)):
            errors.append(f"{name}:vector_shape_invalid")
            continue
        vals = [*mean, *scale, *weights, model.get("intercept")]
        try:
            if any(not math.isfinite(float(x)) for x in vals):
                errors.append(f"{name}:nonfinite_parameters")
            if any(float(x) <= 0 for x in scale):
                errors.append(f"{name}:nonpositive_scale")
        except (TypeError, ValueError):
            errors.append(f"{name}:parameter_not_numeric")
        if name in {"M3", "M4"} and model.get("imputation_sigma_z_mm") is None:
            errors.append(f"{name}:sigma_imputation_missing")
        tau = model.get("sensitivity_threshold")
        try:
            valid_tau = tau is not None and math.isfinite(float(tau)) and float(tau) in {x / 100.0 for x in range(20, 71, 2)}
        except (TypeError, ValueError):
            valid_tau = False
        if not valid_tau:
            errors.append(f"{name}:sensitivity_threshold_invalid")
    return errors


def build_model_bundle(*, run_id: str, software_versions: dict, geometry: dict,
                       preprocessing: dict, postprocessing: dict, baseline_threshold_mm: int,
                       sensitivity_thresholds: dict, models: dict) -> dict:
    bundle = {"schema_version": 1, "methodology_version": 28, "run_id": run_id,
              "status": "ready", "is_example": False, "software_versions": software_versions,
              "geometry": geometry, "preprocessing": preprocessing, "postprocessing": postprocessing,
              "baseline": {"threshold_mm": baseline_threshold_mm, "operator": ">"},
              "main_probability_threshold": 0.50, "probability_operator": ">=",
              "models": {name: {**models[name], "sensitivity_threshold": sensitivity_thresholds[name]}
                         for name in FEATURE_ORDERS if name in models}}
    errors = validate_model_bundle(bundle)
    if errors:
        raise ValueError("model_bundle_invalid:" + ",".join(errors))
    return bundle


def fold_result_schema() -> dict:
    return {
        "session_or_hole": None,
        "outer_test": None,
        "config": None,
        "model": None,
        "metrics": {},
        "coverage": {},
        "imputation": {},
        "n_eval": None,
        "status": "not_run",
    }


def gui_payload(*, kind: str, session_id: str, rgb_path: str | None = None,
                depth_preview_path: str | None = None, mask_path: str | None = None,
                metrics: dict | None = None) -> dict:
    return {
        "kind": kind,
        "session_id": session_id,
        "rgb_path": rgb_path,
        "depth_preview_path": depth_preview_path,
        "mask_path": mask_path,
        "metrics": metrics or {},
    }
