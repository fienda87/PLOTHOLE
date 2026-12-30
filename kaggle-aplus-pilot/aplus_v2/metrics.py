from __future__ import annotations

import numpy as np


def confusion_binary(pred: np.ndarray, gt: np.ndarray, mask: np.ndarray) -> dict:
    p = np.asarray(pred).astype(bool) & mask
    g = np.asarray(gt).astype(bool) & mask
    tp = int(np.count_nonzero(p & g))
    fp = int(np.count_nonzero(p & ~g))
    fn = int(np.count_nonzero(~p & g))
    tn = int(np.count_nonzero((~p) & (~g) & mask))
    total = tp + fp + fn + tn
    if total != int(np.count_nonzero(mask)):
        raise ValueError("confusion total != mask count")
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "n": total}


def metrics_from_confusion(c: dict) -> dict:
    tp, fp, fn = c["tp"], c["fp"], c["fn"]
    denom_iou = tp + fp + fn
    iou = (tp / denom_iou) if denom_iou > 0 else float("nan")
    prec = (tp / (tp + fp)) if (tp + fp) > 0 else float("nan")
    rec = (tp / (tp + fn)) if (tp + fn) > 0 else 0.0
    if (tp + fn) == 0 and (tp + fp) == 0:
        # no GT positive and no prediction: define as nan? but keep explicit
        rec = float("nan")
        f1 = float("nan")
    elif (tp + fp) == 0 and (tp + fn) > 0:
        # GT positive, prediction empty
        prec = float("nan")
        rec = 0.0
        f1 = 0.0
        iou = 0.0
    elif np.isfinite(prec) and (prec + rec) > 0:
        f1 = 2 * prec * rec / (prec + rec)
    else:
        f1 = 0.0 if (tp + fn) > 0 else float("nan")
    return {"iou": iou, "precision": prec, "recall": rec, "f1": f1, **c}


def score_binary(pred: np.ndarray, gt: np.ndarray, mask: np.ndarray) -> dict:
    return metrics_from_confusion(confusion_binary(pred, gt, mask))


def average_precision_continuous(scores: np.ndarray, gt: np.ndarray, mask: np.ndarray) -> float:
    """AP per Bab II: group tied scores at one threshold, no max-interpolation."""
    y = np.asarray(gt).astype(bool)[mask]
    s = np.asarray(scores, dtype=np.float64)[mask]
    n_pos = int(y.sum())
    if n_pos == 0:
        return float("nan")
    order = np.argsort(-s, kind="mergesort")
    s = s[order]
    y = y[order]
    uniq, idx = np.unique(-s, return_index=True)
    # group boundaries from unique descending scores
    bounds = np.sort(idx)
    cum_tp = np.cumsum(y.astype(np.int64))
    precisions = []
    recalls = []
    n = len(y)
    for b in bounds:
        # all items from b to next boundary-1 share the score; threshold includes whole tie group
        pass
    ends = np.append(bounds[1:], n)
    for end in ends:
        tp = int(cum_tp[end - 1])
        fp = int(end) - tp
        precisions.append(tp / max(tp + fp, 1))
        recalls.append(tp / n_pos)
    ap = 0.0
    prev_recall = 0.0
    for p, r in zip(precisions, recalls):
        ap += (r - prev_recall) * p
        prev_recall = r
    return float(ap)


def macro_mean(values: list[float]) -> float:
    vals = [float(v) for v in values if np.isfinite(v)]
    return float(np.mean(vals)) if vals else float("nan")


def paired_contrast(rows_by_hole: dict[str, dict[str, float]], a: str, b: str) -> dict:
    # contrast a-b in percentage points for IoU
    deltas = []
    details = {}
    up = down = tie = 0
    for hole, vals in rows_by_hole.items():
        va, vb = vals.get(a), vals.get(b)
        if va is None or vb is None or not (np.isfinite(va) and np.isfinite(vb)):
            continue
        d = (float(va) - float(vb)) * 100.0
        deltas.append(d)
        details[hole] = d
        if d > 0:
            up += 1
        elif d < 0:
            down += 1
        else:
            tie += 1
    arr = np.array(deltas, dtype=np.float64)
    return {
        "contrast": f"{a}-{b}",
        "unit": "percentage_points_iou",
        "n": int(arr.size),
        "mean_pp": float(np.mean(arr)) if arr.size else float("nan"),
        "median_pp": float(np.median(arr)) if arr.size else float("nan"),
        "up": up, "down": down, "tie": tie,
        "per_hole_pp": details,
    }


def false_positive_rate(pred: np.ndarray, mask: np.ndarray) -> dict:
    p = np.asarray(pred, dtype=bool)
    m = np.asarray(mask, dtype=bool)
    if p.shape != m.shape:
        raise ValueError("fpr_shape_mismatch")
    n = int(m.sum())
    fp = int(np.count_nonzero(p & m))
    return {"fp": fp, "tn": n - fp, "denominator": n,
            "fpr": fp / n if n else float("nan")}


def summarize_h05(pred: np.ndarray, gt: np.ndarray, veval: np.ndarray, *, scene_type: str,
                  scores: np.ndarray | None = None) -> dict:
    """H05 status-aware record metrics; negative FPR is independent of positive IoU."""
    if scene_type not in {"positive", "negative"}:
        raise ValueError("scene_type_invalid")
    p, y, m = (np.asarray(x, dtype=bool) for x in (pred, gt, veval))
    if p.shape != y.shape or p.shape != m.shape:
        raise ValueError("metric_shape_mismatch")
    if not m.any():
        return {"status": "no_eval", "n_eval": 0, "denominator": 0}
    c = confusion_binary(p, y, m)
    out = {"status": "ok", "n_eval": c["n"], "coverage": float(m.mean()), **metrics_from_confusion(c)}
    if scene_type == "negative":
        out["fpr"] = false_positive_rate(p, m)["fpr"]
    elif scores is not None:
        s = np.asarray(scores, dtype=np.float64)
        if s.shape != p.shape:
            raise ValueError("score_shape_mismatch")
        out["ap"] = average_precision_continuous(s, y, m)
    return out


def paired_bootstrap(values: list[float], *, draws: int = 10000, seed: int = 0) -> dict:
    a = np.asarray(values, dtype=np.float64)
    a = a[np.isfinite(a)]
    if not len(a):
        return {"n": 0, "mean": None, "ci95": None}
    rng = np.random.default_rng(seed)
    means = a[rng.integers(0, len(a), size=(draws, len(a)))].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return {"n": int(len(a)), "mean": float(a.mean()), "ci95": [float(lo), float(hi)],
            "draws": int(draws), "seed": int(seed), "unit": "paired_unit"}


def depth_summary_mm(h_m: np.ndarray, mask: np.ndarray, eval_mask: np.ndarray) -> dict:
    m = np.asarray(mask).astype(bool) & np.asarray(eval_mask).astype(bool) & np.isfinite(h_m)
    if not np.any(m):
        return {"n": 0, "H_mm": None, "P95_mm": None, "positive": False, "available": False}
    h_mm = np.asarray(h_m, dtype=np.float64)[m] * 1000.0
    hmax = float(np.max(h_mm))
    return {"n": int(m.sum()), "H_mm": hmax, "P95_mm": float(np.percentile(h_mm, 95)), "positive": bool(hmax > 0), "available": True}


def depth_compare_mm(h_m: np.ndarray, pred_mask: np.ndarray, gt_mask: np.ndarray, eval_mask: np.ndarray) -> dict:
    pred = depth_summary_mm(h_m, pred_mask, eval_mask)
    acuan = depth_summary_mm(h_m, gt_mask, eval_mask)
    delta = None
    if pred["H_mm"] is not None and acuan["H_mm"] is not None:
        delta = float(pred["H_mm"] - acuan["H_mm"])
    return {"pred": pred, "acuan": acuan, "delta_mm": delta}
