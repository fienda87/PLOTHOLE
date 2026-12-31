from __future__ import annotations

import numpy as np

from .security import ExecutionPermit, require_permit


class ConvergenceError(RuntimeError):
    pass


def sigmoid(z: np.ndarray) -> np.ndarray:
    z = np.asarray(z, dtype=np.float64)
    out = np.empty_like(z)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-np.minimum(z[pos], 700.0)))
    ez = np.exp(np.maximum(z[~pos], -700.0))
    out[~pos] = ez / (1.0 + ez)
    return out


def mean_log_loss(y: np.ndarray, p: np.ndarray) -> float:
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    p = np.clip(np.asarray(p, dtype=np.float64).reshape(-1), 1e-15, 1 - 1e-15)
    if y.shape != p.shape or not len(y):
        raise ValueError("y and p must be nonempty vectors of equal length")
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log1p(-p)))


def objective(w: np.ndarray, design: np.ndarray, y: np.ndarray, alpha: float) -> float:
    p = sigmoid(design @ w)
    return mean_log_loss(y, p) + 0.5 * float(alpha) * float(w[1:] @ w[1:])


def fit_logistic_irls(X: np.ndarray, y: np.ndarray, *, alpha: float = 0.01,
                      max_iters: int = 60, atol: float = 1e-8,
                      permit: ExecutionPermit | None = None) -> dict:
    require_permit(permit, {"one-fold", "resume", "main-experiment"})
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64).reshape(-1)
    if X.ndim != 2 or X.shape[0] != y.size or not y.size or not np.isfinite(X).all():
        raise ValueError("training matrix must be finite, 2-D, and aligned with labels")
    if not np.isin(y, [0.0, 1.0]).all():
        raise ValueError("labels must be binary")
    if np.unique(y).size != 2:
        raise ValueError("training labels contain one class")
    if alpha != 0.01:
        raise ValueError("A+ alpha is fixed at 0.01")
    design = np.column_stack((np.ones(len(X)), X))
    w = np.zeros(design.shape[1], dtype=np.float64)
    reg = np.zeros_like(w)
    reg[1:] = alpha
    objective_value = objective(w, design, y, alpha)
    converged = False
    info = {"iterations": 0, "converged": False, "alpha": alpha, "n": int(len(y)), "d": int(X.shape[1])}
    for iteration in range(1, max_iters + 1):
        p = sigmoid(design @ w)
        weights = np.maximum(p * (1 - p), 1e-12)
        grad = design.T @ (p - y) / len(y) + reg * w
        hess = (design.T * weights) @ design / len(y) + np.diag(reg + 1e-12)
        try:
            step = np.linalg.solve(hess, grad)
        except np.linalg.LinAlgError as exc:
            raise ConvergenceError(f"singular_hessian:{exc}") from exc
        step_norm = float(np.linalg.norm(step))
        rate = 1.0
        accepted = False
        for _ in range(24):
            candidate = w - rate * step
            new_obj = objective(candidate, design, y, alpha)
            if np.isfinite(new_obj) and new_obj <= objective_value + 1e-14:
                accepted = True
                break
            rate *= 0.5
        if not accepted:
            if step_norm <= atol:
                converged = True
                break
            raise ConvergenceError("backtracking_failed")
        w, objective_value = candidate, new_obj
        info.update({"iterations": iteration, "step_norm": step_norm * rate, "objective": objective_value})
        if step_norm * rate <= atol:
            converged = True
            break
    if not converged:
        raise ConvergenceError(f"max_iterations:{max_iters}")
    info["converged"] = True
    info["train_mean_log_loss"] = mean_log_loss(y, sigmoid(design @ w))
    return {"weights": w.tolist(), "info": info}


def predict_proba(X: np.ndarray, model: dict, *, permit: ExecutionPermit | None = None) -> np.ndarray:
    require_permit(permit, {"one-fold", "resume", "main-experiment"})
    X = np.asarray(X, dtype=np.float64)
    w = np.asarray(model["weights"], dtype=np.float64)
    if X.ndim != 2 or X.shape[1] + 1 != w.size or not np.isfinite(X).all():
        raise ValueError("prediction matrix invalid or not finite")
    return sigmoid(np.column_stack((np.ones(len(X)), X)) @ w)


def standardize_fit(X: np.ndarray) -> dict:
    X = np.asarray(X, dtype=np.float64)
    if X.ndim != 2 or not X.size or not np.isfinite(X).all():
        raise ValueError("standardization fit requires finite nonempty matrix")
    mean = X.mean(axis=0)
    std = X.std(axis=0, ddof=0)
    return {"mean": mean.tolist(), "scale": np.where(std < 1e-12, 1.0, std).tolist()}


def standardize_apply(X: np.ndarray, stat: dict) -> np.ndarray:
    a = (np.asarray(X, dtype=np.float64) - np.asarray(stat["mean"])) / np.asarray(stat["scale"])
    if not np.isfinite(a).all():
        raise ValueError("standardized data contain nonfinite values")
    return a


def impute_sigma_train(values: np.ndarray) -> dict:
    v = np.asarray(values, dtype=np.float64).reshape(-1)
    observed = v[np.isfinite(v)]
    if not observed.size:
        raise ValueError("all sigma_z training values are missing")
    return {"median_mm": float(np.median(observed)), "n_observed": int(observed.size),
            "n_missing": int(v.size - observed.size)}


def impute_sigma_apply(values: np.ndarray, median_mm: float) -> np.ndarray:
    out = np.asarray(values, dtype=np.float64).copy()
    if np.isinf(out).any():
        raise ValueError("infinite sigma_z value")
    out[np.isnan(out)] = float(median_mm)
    return out
