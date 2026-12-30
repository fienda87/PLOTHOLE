from __future__ import annotations

import numpy as np


def center_roi(shape: tuple[int, int], box: tuple[int, int, int, int] | None = None) -> tuple[slice, slice]:
    h, w = shape
    if box is None:
        # default center box similar to legacy scripts: use middle area
        y0, y1 = h // 4, 3 * h // 4
        x0, x1 = w // 4, 3 * w // 4
        return slice(y0, y1), slice(x0, x1)
    x0, x1, y0, y1 = box
    return slice(int(y0), int(y1)), slice(int(x0), int(x1))


def frame_center_medians_mm(depth_frames_m: np.ndarray, roi: tuple[slice, slice] | None = None) -> np.ndarray:
    """depth_frames_m: (T,H,W) meters/NaN. Returns per-frame median in mm."""
    arr = np.asarray(depth_frames_m)
    if arr.ndim != 3:
        raise ValueError("depth_frames must be (T,H,W)")
    if roi is None:
        roi = center_roi(arr.shape[1:])
    ys, xs = roi
    meds = []
    for i in range(arr.shape[0]):
        patch = arr[i, ys, xs]
        v = patch[np.isfinite(patch) & (patch > 0)]
        meds.append(np.nan if v.size == 0 else float(np.median(v) * 1000.0))
    return np.asarray(meds, dtype=np.float64)


def drift_metrics_mm(depth_frames_m: np.ndarray, roi=None) -> dict:
    meds = frame_center_medians_mm(depth_frames_m, roi=roi)
    valid = meds[np.isfinite(meds)]
    if valid.size == 0:
        return {"n_frames": int(meds.size), "n_valid_frames": 0, "D_mm": None, "delta_end_start_mm": None, "status": "empty"}
    p95 = float(np.percentile(valid, 95))
    p5 = float(np.percentile(valid, 5))
    d = p95 - p5
    delta = float(valid[-1] - valid[0])
    return {
        "n_frames": int(meds.size),
        "n_valid_frames": int(valid.size),
        "P95_mm": p95,
        "P5_mm": p5,
        "D_mm": d,
        "delta_end_start_mm": delta,
    }


def qc_distance_ok(distance_m: float, nominal: float = 0.70, tol: float = 0.02) -> bool:
    return abs(float(distance_m) - float(nominal)) <= float(tol)


def qc_drift_ok(D_mm: float | None, threshold_mm: float = 5.0) -> bool | None:
    if D_mm is None or not np.isfinite(D_mm):
        return None
    return float(D_mm) <= float(threshold_mm)
