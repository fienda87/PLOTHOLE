from __future__ import annotations

import json
import math
import os
import tempfile
import math
from pathlib import Path

import numpy as np


def ensure_dir(path: str | Path) -> Path:
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


def save_json(path: str | Path, data) -> None:
    atomic_write_json(path, data)


def atomic_write_json(path: str | Path, data) -> None:
    p = Path(path)
    ensure_dir(p.parent)
    fd, name = tempfile.mkstemp(prefix=p.name + ".", suffix=".partial", dir=p.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            json.dump(_json_safe(data), f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, p)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _json_safe(value):
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if hasattr(value, "item"):
        return _json_safe(value.item())
    return value


def atomic_npz(path: str | Path, **arrays) -> None:
    import numpy as np
    p = Path(path)
    ensure_dir(p.parent)
    fd, name = tempfile.mkstemp(prefix=p.name + ".", suffix=".partial", dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            np.savez_compressed(f, **arrays)
            f.flush()
            os.fsync(f.fileno())
        os.replace(name, p)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def load_json(path: str | Path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def sha256_file(path: str | Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def is_finite_positive(x: np.ndarray) -> np.ndarray:
    return np.isfinite(x) & (x > 0)


def sigma_support_min(n_frames: int) -> int:
    return max(3, int(math.ceil(n_frames / 2)))


def stable_median(values: np.ndarray) -> float:
    v = np.asarray(values)
    v = v[np.isfinite(v)]
    if v.size == 0:
        return float("nan")
    return float(np.median(v))


def mean_std(x: np.ndarray, axis=0):
    x = np.asarray(x, dtype=np.float64)
    mean = np.nanmean(x, axis=axis)
    std = np.nanstd(x, axis=axis)
    return mean, std
