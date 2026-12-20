"""Uji eksternal pada dataset pothole stereo Fan dkk. (2019), IEEE TIP.

Data: https://github.com/ruirangerfan/stereo_pothole_datasets
Tiap folder sampel berisi ptcloud .mat (xyzPoints, mm), label .png (pothole merah),
opsional disp .mat. Crop mengikuti kotak GT + 150 px (satu lubang per crop).

Jalankan: python uji_eksternal.py <folder> [<folder> ...]
Output: metrik per frame (in-sample) + leave-one-frame-out (LOFO) macro IoU.
Ini uji asap rancangan, bukan hasil penelitian.
"""
from __future__ import annotations

import glob
import os
import sys
import time

import numpy as np
import scipy.io as sio
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import features as F  # noqa: E402
import pothole as P  # noqa: E402
import segment as S  # noqa: E402

MARGIN = 150


def load_frame(folder):
    mats = glob.glob(os.path.join(folder, "ptcloud*.mat")) or glob.glob(os.path.join(folder, "*.mat"))
    xyz = sio.loadmat(mats[0])["xyzPoints"].astype(np.float64) / 1000.0
    lab = np.array(Image.open(glob.glob(os.path.join(folder, "label*.png"))[0]))
    gt = lab[..., 0] > 0
    valid = np.isfinite(xyz).all(2) & (xyz[..., 2] > 0.05) & (xyz[..., 2] < 3.0)
    ys, xs = np.nonzero(gt)
    y0, y1 = max(0, ys.min() - MARGIN), min(gt.shape[0], ys.max() + MARGIN + 1)
    x0, x1 = max(0, xs.min() - MARGIN), min(gt.shape[1], xs.max() + MARGIN + 1)
    g, v, gg = xyz[y0:y1, x0:x1], valid[y0:y1, x0:x1], gt[y0:y1, x0:x1]
    cloud = g[v]
    rng = np.random.default_rng(0)
    sub = cloud[rng.choice(len(cloud), min(40000, len(cloud)), replace=False)]
    plane, _, diag = P.fit_reference_plane(
        sub, 0.005, 0.005, 3.0, rng=np.random.default_rng(0), view_origin=(0, 0, 0))
    feats, _ = F._features_from_grid(g, v, plane=plane)
    em = v.copy()
    for k in ("theta", "kappa", "roughness"):
        em &= np.isfinite(feats[k])
    return feats, gg & em, em, diag


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    t0 = time.time()
    data = []
    for folder in argv:
        name = os.path.basename(os.path.normpath(folder))
        feats, gt, em, diag = load_frame(folder)
        data.append((name, feats, gt, em))
        print("== %s eval %d gt_pos %d (%.2f%%) rms=%.2fmm inl=%.3f" % (
            name, em.sum(), gt.sum(), 100 * gt.sum() / em.sum(),
            diag.get("rms", 0) * 1e3, diag.get("inlier_ratio", 0)))
        for k in ("h", "theta", "kappa", "roughness"):
            vv = feats[k][em]
            print("   %-9s in p50=%.4g | out p50=%.4g" % (
                k, np.median(vv[gt[em]]), np.median(vv[(~gt)[em]])))
        base = S.baseline_mask(feats) & em
        row = [("baseline", S.score_mask(base, gt, em))]
        for var, names in S.VARIANTS.items():
            m = S.fit_variant(feats, gt, em, names)
            row.append((var, S.score_mask(S.predict_variant(feats, em, m), gt, em)))
        print("   in-sample: " + " ".join("%s=%.3f" % (a, b["iou"]) for a, b in row))
    print("waktu fitur+evaluasi %.1fs" % (time.time() - t0))

    groups = [dict(name=n, feats=f, gt=g, eval_mask=e) for n, f, g, e in data]
    rows = S.lofo_eval(groups)
    print("\nLOFO (latih n-1 frame, uji 1 frame; standardisasi gabungan latih):")
    for r in rows:
        m = r["macro"]
        print("  %-8s IoU=%.3f prec=%.3f recall=%.3f F1=%.3f | %s" % (
            r["variant"], m["iou"], m["precision"], m["recall"], m["f1"],
            " ".join("%.3f" % s["iou"] for s in r["folds"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
