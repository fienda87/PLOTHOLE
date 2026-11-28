"""Provenance: commit, hash skrip, status working tree, parameter baseline."""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import time


def _git(*args):
    try:
        return subprocess.run(["git", *args], capture_output=True, text=True,
                              timeout=10).stdout.strip()
    except Exception:
        return ""


def sha(path):
    try:
        return hashlib.sha256(open(path, "rb").read()).hexdigest()[:16]
    except OSError:
        return "missing"


def meta(script=None, baseline=None, extra=None):
    return dict(
        timestamp=time.strftime("%Y-%m-%dT%H:%M:%S"),
        git_commit=_git("rev-parse", "--short", "HEAD") or "no-git",
        git_dirty=bool(_git("status", "--porcelain")),
        script=script,
        script_sha256=sha(script) if script else None,
        pothole_sha256=sha("pothole.py"),
        python=platform.python_version(),
        baseline=baseline or {},
        extra=extra or {},
    )


if __name__ == "__main__":
    import numpy
    import scipy

    m = meta("diag_shallow.py",
             baseline=dict(voxel_mm=2, cell_mm=2, tau_mm=5, t_hole_mm=5,
                           fill="R2", ring_factor=3.0, sor="k=20,std=2.0",
                           ransac_iters=2000, ransac_seed=0,
                           orientation="view_origin"),
             extra=dict(numpy=numpy.__version__, scipy=scipy.__version__,
                        note="B0 = sintetis saja; baseline lapangan diturunkan dari E2"))
    os.makedirs("data", exist_ok=True)
    json.dump(m, open("data/run_meta.json", "w", encoding="utf-8"), indent=1)
    print(json.dumps(m, indent=1))
