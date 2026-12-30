from __future__ import annotations

import platform
try:
    import resource
except ImportError:  # Windows; Kaggle/Linux provides this module.
    resource = None


def peak_rss_mb() -> float | None:
    if resource is None:
        return None
    value = float(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return value / (1024 * 1024) if platform.system() == "Darwin" else value / 1024.0
