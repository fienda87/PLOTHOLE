"""Segmentasi 3D biner per titik: baseline RANSAC+ambang vs ablasi fitur A-D.

Varian (kumulatif):
  baseline : pothole.py, ROI = komponen terbesar h > t_hole lalu fill holes
  A        : h
  B        : h + theta
  C        : h + theta + kappa
  D        : h + theta + kappa + roughness

Model: regresi logistik (NumPy) pada fitur yang distandarkan (median, std)
data pengembangan. Metrik: IoU, precision, recall, F1 pada piksel berlabel.
GT: labels_gt.npy (H, W) 0/1 di folder sesi atau --labels.

Pemakaian:
  python segment.py --session data/<sesi>                 # butuh labels_gt.npy
  python segment.py --session data/<sesi> --labels path
  python segment.py --session data/lubang01 data/lubang02 ...   # LOFO makro
  python segment.py --selftest
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
from scipy import ndimage

import pothole as P
import features as F

VARIANTS = {
    "A": ("h",),
    "B": ("h", "theta"),
    "C": ("h", "theta", "kappa"),
    "D": ("h", "theta", "kappa", "roughness"),
}


def baseline_mask(feats, t_hole=0.005):
    """RANSAC + depth threshold: ROI komponen terbesar h > t_hole (gaya pothole.py)."""
    h = feats["h"]
    deep = np.isfinite(h) & (h > t_hole)
    lab, n = ndimage.label(deep, structure=np.ones((3, 3)))
    if n == 0:
        return np.zeros_like(deep)
    sizes = ndimage.sum(deep, lab, range(1, n + 1))
    roi = ndimage.binary_fill_holes(lab == int(np.argmax(sizes)) + 1)
    return roi


def load_session(folder, labels=None):
    med = np.load(os.path.join(folder, "depth_median.npy"))
    K = np.load(os.path.join(folder, "K.npy"))
    feats, info = F.compute_features(med, K)  # grid asli, tanpa crop (naskah v120)
    h = feats["h"]
    valid = np.isfinite(h)
    gt = None
    if labels is None:
        p = os.path.join(folder, "labels_gt.npy")
        if os.path.exists(p):
            labels = p
    if labels:
        gt = np.load(labels).astype(np.uint8) > 0
    return feats, info, valid, gt


def _design(feats, names, valid, med=None, scale=None):
    cols = []
    for k in names:
        v = np.asarray(feats[k], dtype=np.float64)
        v = np.where(np.isfinite(v), v, np.nan)
        cols.append(v)
    X = np.stack(cols, axis=-1)
    if med is None:
        med = np.nanmean(X[valid], axis=0)
        scale = np.nanstd(X[valid], axis=0)
    scale = np.where(scale < 1e-9, 1.0, scale)
    Z = (X - med) / scale
    Z = np.where(np.isfinite(Z), Z, 0.0)
    return Z.reshape(-1, len(names)), med, scale


def fit_logistic(X, y, l2=1e-2, iters=40):
    """Newton/IRLS regresi logistik; X (N, d) sudah distandarkan."""
    n, d = X.shape
    D = np.column_stack([np.ones(n), X])
    w = np.zeros(d + 1)
    y = y.astype(np.float64)
    reg = l2 * np.r_[0.0, np.ones(d)]
    for _ in range(iters):
        z = np.clip(D @ w, -30.0, 30.0)
        p = 1.0 / (1.0 + np.exp(-z))
        W = np.maximum(p * (1.0 - p), 1e-6)
        g = D.T @ (p - y) + reg * w
        H = (D * W[:, None]).T @ D + np.diag(reg + 1e-9)
        step = np.linalg.solve(H, g)
        w -= step
        if float(np.linalg.norm(step)) < 1e-8:
            break
    return w


def proba(w, Z):
    D = np.column_stack([np.ones(len(Z)), Z])
    return 1.0 / (1.0 + np.exp(-np.clip(D @ w, -30.0, 30.0)))


def fit_variant(feats, gt, valid, names, max_n=60000, seed=0):
    Z, med, scale = _design(feats, names, valid)
    idx = np.flatnonzero(valid.ravel())
    y = gt.ravel()
    if len(idx) > max_n:
        rng = np.random.default_rng(seed)
        idx = np.sort(rng.choice(idx, max_n, replace=False))
    w = fit_logistic(Z[idx], y[idx])
    return dict(w=w, med=med, scale=scale, names=list(names))


def predict_variant(feats, valid, model, thresh=0.5):
    names = model["names"]
    Z, _, _ = _design(feats, names, valid, np.asarray(model["med"]), np.asarray(model["scale"]))
    p = proba(np.asarray(model["w"]), Z).reshape(valid.shape)
    return valid & (p >= thresh)


def score_mask(pred, gt, mask):
    p = pred & mask
    g = gt & mask
    tp = int(np.count_nonzero(p & g))
    fp = int(np.count_nonzero(p & ~g))
    fn = int(np.count_nonzero(~p & g))
    iou = tp / (tp + fp + fn) if (tp + fp + fn) else float("nan")
    prec = tp / (tp + fp) if (tp + fp) else float("nan")
    rec = tp / (tp + fn) if (tp + fn) else float("nan")
    f1 = 2 * prec * rec / (prec + rec) if prec + rec > 0 else 0.0
    return dict(tp=tp, fp=fp, fn=fn, iou=iou, precision=prec, recall=rec, f1=f1)


def depth_summary(feats, mask, eval_mask):
    """H(M) dan P95 sesuai Persamaan (2.16): semua h dalam M ∩ V, tanpa buang negatif."""
    m = mask & eval_mask & np.isfinite(feats["h"])
    if not m.any():
        return dict(n=0, H_mm=None, P95_mm=None, positive=False)
    h_mm = feats["h"][m] * 1000.0
    H_mm = float(h_mm.max())
    return dict(n=int(m.sum()), H_mm=H_mm,
                P95_mm=float(np.percentile(h_mm, 95)), positive=bool(H_mm > 0))


def depth_compare(feats, pred, gt, eval_mask):
    """Hpred, Hacuan, Δmask = Hpred - Hacuan dalam mm (Persamaan 3.1)."""
    p = depth_summary(feats, pred, eval_mask)
    r = depth_summary(feats, gt, eval_mask)
    d = p["H_mm"] - r["H_mm"] if p["H_mm"] is not None and r["H_mm"] is not None else None
    return dict(pred=p, acuan=r, delta_mm=d)


def eval_mask_for(feats, valid):
    em = valid.copy()
    for k in ("h", "theta", "kappa", "roughness"):
        em &= np.isfinite(feats[k])
    return em


def _macro(scores):
    out = {}
    for k in ("iou", "precision", "recall", "f1"):
        vs = [s[k] for s in scores if np.isfinite(s[k])]
        out[k] = float(np.mean(vs)) if vs else float("nan")
    return out


def lofo_eval(groups, max_n=30000, seed=0, thresh=0.5):
    """Evaluasi leave-one-group-out (satu lubang = satu grup).

    groups: list dict(name, feats, gt, eval_mask). Standardisasi mean-SD
    dihitung pada gabungan data latih (n-1 lubang), bukan per sesi uji.
    Baseline dievaluasi per grup; A-D dilatih ulang tiap fold.
    """
    if len(groups) < 2:
        raise ValueError("LOFO butuh minimal 2 kelompok")
    base = [score_mask(baseline_mask(g["feats"]) & g["eval_mask"],
                       g["gt"], g["eval_mask"]) for g in groups]
    rows = [dict(variant="baseline", macro=_macro(base), folds=base)]
    for var, names in VARIANTS.items():
        folds = []
        for i, gte in enumerate(groups):
            rng = np.random.default_rng(seed + i)
            parts = []
            for j, g in enumerate(groups):
                if j == i:
                    continue
                X = np.stack([np.asarray(g["feats"][k], np.float64) for k in names],
                             axis=-1).reshape(-1, len(names))
                idx = np.flatnonzero(g["eval_mask"].ravel())
                if len(idx) > max_n:
                    idx = np.sort(rng.choice(idx, max_n, replace=False))
                parts.append((X[idx], g["gt"].ravel()[idx]))
            V = np.vstack([p[0] for p in parts])
            med = np.nanmean(V, axis=0)
            scale = np.nanstd(V, axis=0)
            scale = np.where(scale < 1e-9, 1.0, scale)
            Z = np.vstack([(p[0] - med) / scale for p in parts])
            Z = np.where(np.isfinite(Z), Z, 0.0)
            w = fit_logistic(Z, np.concatenate([p[1] for p in parts]))
            Zte, _, _ = _design(gte["feats"], names, gte["eval_mask"], med, scale)
            pred = gte["eval_mask"] & (proba(w, Zte).reshape(gte["eval_mask"].shape) >= thresh)
            folds.append(score_mask(pred, gte["gt"], gte["eval_mask"]))
        rows.append(dict(variant=var, macro=_macro(folds), folds=folds))
    return rows


def run_lofo(folders):
    if len(folders) < 2:
        raise SystemExit("LOFO butuh minimal 2 folder sesi")
    groups = []
    for folder in folders:
        feats, info, valid, gt = load_session(folder)
        if gt is None:
            raise SystemExit(f"labels_gt.npy tidak ada di {folder}")
        if gt.shape != feats["h"].shape:
            raise SystemExit(f"bentuk GT {folder} {gt.shape} != citra {feats['h'].shape}")
        groups.append(dict(name=os.path.basename(os.path.normpath(folder)),
                           feats=feats, gt=gt, eval_mask=eval_mask_for(feats, valid)))
    return lofo_eval(groups), groups


def print_lofo(rows, groups):
    n = len(groups)
    print(f"LOFO {n} lubang (latih {n - 1}, uji 1; makro per lubang)")
    print(f"{'varian':10s} {'IoU':>7s} {'prec':>7s} {'recall':>7s} {'F1':>7s}")
    for r in rows:
        m = r["macro"]
        print(f"{r['variant']:10s} {m['iou']:7.3f} {m['precision']:7.3f} "
              f"{m['recall']:7.3f} {m['f1']:7.3f}")
    print("\nIoU per lubang:")
    print(f"{'lubang':28s} " + " ".join(f"{r['variant']:>8s}" for r in rows))
    for i, g in enumerate(groups):
        print(f"{g['name'][:28]:28s} " + " ".join(f"{r['folds'][i]['iou']:8.3f}" for r in rows))


def selftest():
    rng = np.random.default_rng(0)
    shape = (24, 24)
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    groups = []
    for gi in range(3):
        gt = (xx - 12 + gi) ** 2 + (yy - 12) ** 2 < (5 + gi) ** 2
        feats = dict(
            h=np.where(gt, 0.02, 0.0) + rng.normal(0, 0.002, shape),
            theta=np.where(gt, 40.0, 3.0) + rng.normal(0, 5, shape),
            kappa=np.clip(np.where(gt, 0.03, 0.002) + rng.normal(0, 0.003, shape), 0, 1),
            roughness=np.clip(np.where(gt, 0.001, 0.0003) + rng.normal(0, 0.0002, shape), 0, None))
        groups.append(dict(name=f"g{gi}", feats=feats, gt=gt,
                           eval_mask=np.ones(shape, bool)))
    rows = lofo_eval(groups)
    assert [r["variant"] for r in rows] == ["baseline"] + list(VARIANTS)
    for r in rows:
        for k in ("iou", "precision", "recall", "f1"):
            assert np.isfinite(r["macro"][k]), (r["variant"], k)
        assert r["macro"]["iou"] == np.nanmean([s["iou"] for s in r["folds"]])
    for r in rows[1:]:
        assert r["macro"]["iou"] > 0.5, (r["variant"], r["macro"]["iou"])
    print("segment selftest OK")
    for r in rows:
        print(f"  {r['variant']:9s} IoU={r['macro']['iou']:.3f}")
    return 0


def run(folder, labels=None):
    feats, info, valid, gt = load_session(folder, labels)
    if gt is None:
        raise SystemExit("labels_gt.npy tidak ada; sertakan --labels path")
    if gt.shape != feats["h"].shape:
        raise SystemExit(f"bentuk GT {gt.shape} != citra {feats['h'].shape}")
    # piksel evaluasi seragam untuk semua metode: valid + semua fitur terhitung
    eval_mask = eval_mask_for(feats, valid)
    rows = []
    base = baseline_mask(feats) & eval_mask
    rows.append(("baseline", score_mask(base, gt, eval_mask)))
    for name, names in VARIANTS.items():
        m = fit_variant(feats, gt, eval_mask, names)
        pred = predict_variant(feats, eval_mask, m)
        rows.append((name, score_mask(pred, gt, eval_mask)))
    return rows, info, eval_mask, gt


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--session", nargs="+", required=False,
                    help="folder sesi (satu, atau >1 dengan --lofo)")
    ap.add_argument("--labels", default=None)
    ap.add_argument("--lofo", action="store_true", help="leave-one-hole-out lintas sesi")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.session:
        ap.error("--session wajib diisi")
    if len(a.session) == 1 and not a.lofo:
        rows, info, eval_mask, gt = run(a.session[0], a.labels)
        print(f"sesi: {a.session[0]}  piksel evaluasi: {int(eval_mask.sum())}  "
              f"GT positif: {int((gt & eval_mask).sum())}  rms bidang: {info.get('plane_rms')}")
        print(f"{'varian':10s} {'IoU':>7s} {'prec':>7s} {'recall':>7s} {'F1':>7s} "
              f"{'TP':>7s} {'FP':>7s} {'FN':>7s}")
        for name, m in rows:
            print(f"{name:10s} {m['iou']:7.3f} {m['precision']:7.3f} {m['recall']:7.3f} "
                  f"{m['f1']:7.3f} {m['tp']:7d} {m['fp']:7d} {m['fn']:7d}")
        return 0
    if a.labels:
        raise SystemExit("--labels hanya untuk satu sesi; LOFO memakai labels_gt.npy per folder")
    rows, groups = run_lofo(a.session)
    print_lofo(rows, groups)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
