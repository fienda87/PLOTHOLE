from __future__ import annotations

import hashlib
import numpy as np


def _pick_linspace(indices: np.ndarray, count: int) -> np.ndarray:
    indices = np.asarray(indices)
    if count <= 0:
        return indices[:0]
    if len(indices) <= count:
        return indices
    pos = np.linspace(0, len(indices) - 1, count)
    return indices[np.round(pos).astype(np.int64)]


def stratified_sample_indices(mask: np.ndarray, gt: np.ndarray, max_n: int = 10000) -> dict:
    """Deterministic proportional stratified sample without replacement.
    mask: eligible pixels. gt: binary labels.
    Returns dict with idx, n_pos, n_neg, n_total.
    """
    mask = np.asarray(mask).astype(bool)
    gt = np.asarray(gt).astype(bool)
    ev = np.flatnonzero(mask.ravel())
    labels = gt.ravel()[ev]
    pos = ev[labels]
    neg = ev[~labels]
    n = min(int(max_n), len(ev))
    if n <= 0:
        return {"idx": ev[:0], "n_pos": 0, "n_neg": 0, "n_total": 0, "n_available": int(len(ev))}
    # proportional
    n_pos = int(round((len(pos) / max(len(ev), 1)) * n))
    # keep feasibility
    n_pos = min(n_pos, len(pos))
    n_neg = n - n_pos
    if n_neg > len(neg):
        n_neg = len(neg)
        n_pos = min(len(pos), n - n_neg)
    pick_pos = _pick_linspace(pos, n_pos)
    pick_neg = _pick_linspace(neg, n_neg)
    idx = np.sort(np.concatenate([pick_pos, pick_neg]))
    return {
        "idx": idx,
        "n_pos": int(len(pick_pos)),
        "n_neg": int(len(pick_neg)),
        "n_total": int(len(idx)),
        "n_available": int(len(ev)),
        "n_pos_available": int(len(pos)),
        "n_neg_available": int(len(neg)),
    }


def main_train_sample_indices(mask: np.ndarray, gt: np.ndarray, *, scene_type: str,
                              seed: int = 0, max_n: int = 10000) -> dict:
    """v28 sampling: proportional Python-round positive; uniform negative, no replacement."""
    mask = np.asarray(mask, dtype=bool)
    gt = np.asarray(gt, dtype=bool)
    if mask.shape != gt.shape or scene_type not in {"positive", "negative"}:
        raise ValueError("sampling_shape_or_scene_type_invalid")
    eligible = np.flatnonzero(mask.ravel())
    labels = gt.ravel()[eligible]
    if scene_type == "negative" and labels.any():
        raise ValueError("confirmed_negative_contains_positive_labels")
    n = min(max(0, int(max_n)), int(eligible.size))
    if n == eligible.size:
        picked = eligible
    elif n == 0:
        picked = eligible[:0]
    elif scene_type == "negative":
        picked = np.sort(np.random.default_rng(seed).choice(eligible, n, replace=False))
    else:
        pos, neg = eligible[labels], eligible[~labels]
        if not len(pos) or not len(neg):
            picked = _pick_linspace(eligible, n)
        else:
            n_pos = min(9999, max(1, round(len(pos) / len(eligible) * n)))
            n_pos = min(n_pos, len(pos), n - 1)
            n_neg = n - n_pos
            if n_neg > len(neg):
                n_neg = len(neg)
                n_pos = n - n_neg
            picked = np.sort(np.concatenate((_pick_linspace(pos, n_pos), _pick_linspace(neg, n_neg))))
    return {"idx": picked, "n_total": int(picked.size), "n_available": int(eligible.size),
            "n_pos": int(np.count_nonzero(gt.ravel()[picked])),
            "n_neg": int(picked.size - np.count_nonzero(gt.ravel()[picked])),
            "seed": int(seed), "scene_type": scene_type}


def indices_hash(idx: np.ndarray) -> str:
    arr = np.asarray(idx)
    h = hashlib.sha256()
    h.update(str(arr.dtype).encode())
    h.update(str(arr.shape).encode())
    h.update(arr.tobytes())
    return h.hexdigest()


def save_indices_npz(path, idx: np.ndarray, meta: dict) -> None:
    np.savez_compressed(path, idx=np.asarray(idx), meta_json=np.array([json_dumps(meta)]))


def json_dumps(obj) -> str:
    import json
    return json.dumps(obj, ensure_ascii=False, sort_keys=True)
