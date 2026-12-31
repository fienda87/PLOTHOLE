from __future__ import annotations

import numpy as np
from scipy import ndimage


def largest_component_pp(mask: np.ndarray, eval_mask: np.ndarray) -> np.ndarray:
    """8-connected largest component, row-major tie break, fill holes, then Veval."""
    raw = np.asarray(mask, dtype=bool)
    ev = np.asarray(eval_mask, dtype=bool)
    if raw.shape != ev.shape:
        raise ValueError("postprocess_shape_mismatch")
    labels, count = ndimage.label(raw & ev, structure=np.ones((3, 3), dtype=bool))
    if count == 0:
        return np.zeros_like(ev)
    sizes = np.bincount(labels.ravel(), minlength=count + 1)[1:]
    # argmax picks first label; ndimage labels in row-major scan order.
    selected = labels == (int(np.argmax(sizes)) + 1)
    return ndimage.binary_fill_holes(selected) & ev


def baseline_depth_mask(h_m: np.ndarray, eval_mask: np.ndarray, t_hole_mm: float, *,
                        postprocess: bool = True) -> np.ndarray:
    """Threshold h>t in mm; optionally apply historical largest-component/fill PP."""
    h = np.asarray(h_m)
    ev = np.asarray(eval_mask).astype(bool)
    deep = np.isfinite(h) & (h > (float(t_hole_mm) / 1000.0)) & ev
    if not postprocess:
        return deep
    return largest_component_pp(deep, ev)


def baseline_depth_raw(h_m: np.ndarray, eval_mask: np.ndarray, t_hole_mm: float) -> np.ndarray:
    """Baseline-A: strict depth threshold with no post-processing."""
    return baseline_depth_mask(h_m, eval_mask, t_hole_mm, postprocess=False)
